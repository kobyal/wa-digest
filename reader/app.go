package main

import (
	"context"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waCompanionReg"
	"go.mau.fi/whatsmeow/store"
	"go.mau.fi/whatsmeow/store/sqlstore"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
	waLog "go.mau.fi/whatsmeow/util/log"
	"google.golang.org/protobuf/proto"
)

// historyDays caps how far back the first history sync is asked for and stored.
const historyDays = 3

func init() {
	// The name shown on your phone under Linked devices.
	store.SetOSInfo("wa-digest reader", [3]uint32{0, 1, 0})
	hs := store.DeviceProps.HistorySyncConfig
	hs.FullSyncDaysLimit = proto.Uint32(historyDays)
	hs.RecentSyncDaysLimit = proto.Uint32(historyDays)
	hs.SupportCallLogHistory = proto.Bool(false)
	store.DeviceProps.RequireFullSync = proto.Bool(false)
	store.DeviceProps.PlatformType = waCompanionReg.DeviceProps_UNKNOWN.Enum()
}

// App holds the open stores and the whatsmeow client.
type App struct {
	dir    string
	lock   *os.File
	cont   *sqlstore.Container
	cli    *whatsmeow.Client
	msgs   *MsgDB
	stored atomic.Int64
}

// dataDir is $WA_DIGEST_DATA, else ./data in the current directory.
func dataDir() string {
	if d := os.Getenv("WA_DIGEST_DATA"); d != "" {
		return d
	}
	return "data"
}

func ensureDataDir() (string, error) {
	dir := dataDir()
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return "", err
	}
	return dir, os.Chmod(dir, 0o700)
}

// openApp opens the session store and the message DB, and takes data/wa.lock so only one
// process ever holds the WhatsApp connection (two would kick each other off).
func openApp() (*App, error) {
	dir, err := ensureDataDir()
	if err != nil {
		return nil, err
	}
	lock, err := os.OpenFile(filepath.Join(dir, "wa.lock"), os.O_RDWR|os.O_CREATE, 0o600)
	if err != nil {
		return nil, err
	}
	if err := syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		lock.Close()
		return nil, fmt.Errorf("another wa-reader process holds %s", lock.Name())
	}
	logw := io.Writer(io.Discard)
	if f, err := os.OpenFile(filepath.Join(dir, "wa.log"), os.O_WRONLY|os.O_CREATE|os.O_APPEND, 0o600); err == nil {
		logw = f
	}
	logger := waLog.Zerolog(newLogger(logw))
	a := &App{dir: dir, lock: lock}

	sdb, err := openPrivateSQLite(filepath.Join(dir, "session.db"))
	if err != nil {
		return nil, fmt.Errorf("session.db: %w", err)
	}
	a.cont = sqlstore.NewWithDB(sdb, "sqlite", logger.Sub("store"))
	if err := a.cont.Upgrade(context.Background()); err != nil {
		return nil, fmt.Errorf("session.db upgrade: %w", err)
	}
	dev, err := a.cont.GetFirstDevice(context.Background())
	if err != nil {
		return nil, err
	}
	if a.msgs, err = openMsgDB(filepath.Join(dir, "wa.db")); err != nil {
		return nil, fmt.Errorf("wa.db: %w", err)
	}
	cli := whatsmeow.NewClient(dev, logger.Sub("client"))
	cli.EnableAutoReconnect = true
	cli.InitialAutoReconnect = true
	// No SendPresence (the device never looks "online"), no MarkRead (no blue ticks). Sending is off unless
	// WA_DIGEST_SEND_TO is set, and then only to that one chat (send.go).
	cli.AutomaticMessageRerequestFromPhone = false
	a.cli = cli
	return a, nil
}

func (a *App) Close() {
	if a.cli != nil {
		a.cli.Disconnect()
	}
	if a.msgs != nil {
		a.msgs.Close()
	}
	if a.cont != nil {
		a.cont.Close()
	}
	a.lock.Close()
}

// normalize maps a LID JID to the phone-number JID when known, and drops the device part.
func (a *App) normalize(ctx context.Context, jid, alt types.JID) types.JID {
	jid = jid.ToNonAD()
	if jid.Server != types.HiddenUserServer {
		return jid
	}
	if alt.Server == types.DefaultUserServer {
		return alt.ToNonAD()
	}
	if pn, err := a.cli.Store.LIDs.GetPNForLID(ctx, jid); err == nil && !pn.IsEmpty() {
		return pn.ToNonAD()
	}
	return jid
}

var groupNamed sync.Map // group jid -> named once in this run

func (a *App) nameGroup(chat types.JID) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	if gi, err := a.cli.GetGroupInfo(ctx, chat); err == nil && gi.Name != "" {
		_ = a.msgs.UpsertContact(chat.ToNonAD().String(), gi.Name)
	}
}

func (a *App) handleMessage(ctx context.Context, evt *events.Message) {
	chat := evt.Info.Chat
	if !evt.Info.IsGroup {
		if !isDMChat(chat) {
			return // status, newsletters, broadcast lists: not stored
		}
		alt := evt.Info.SenderAlt
		if evt.Info.IsFromMe {
			alt = evt.Info.RecipientAlt
		}
		chat = a.normalize(ctx, chat, alt)
	}
	if id, text, ok := editOf(evt.Message); ok {
		_ = a.msgs.EditText(chat.String(), id, text)
		return
	}
	rec, ok := toRecord(evt, chat, a.normalize(ctx, evt.Info.Sender, evt.Info.SenderAlt))
	if !ok {
		return
	}
	if err := a.msgs.InsertMessage(rec, evt.Info.PushName); err != nil {
		return
	}
	a.stored.Add(1)
	if !evt.Info.IsFromMe && evt.Info.PushName != "" {
		_ = a.msgs.UpsertContact(rec.SenderJID, evt.Info.PushName)
	}
	if evt.Info.IsGroup {
		if _, seen := groupNamed.LoadOrStore(rec.ChatJID, true); !seen {
			go a.nameGroup(evt.Info.Chat) // store the group's name, so a category file can be written by name
		}
	}
}

func (a *App) handleHistory(ctx context.Context, hs *events.HistorySync) {
	cutoff := time.Now().AddDate(0, 0, -historyDays)
	for _, conv := range hs.Data.GetConversations() {
		chat, err := types.ParseJID(conv.GetID())
		if err != nil || !(isDMChat(chat) || chat.Server == types.GroupServer) {
			continue
		}
		for _, hm := range conv.GetMessages() {
			evt, err := a.cli.ParseWebMessage(chat, hm.GetMessage())
			if err != nil || evt.Info.Timestamp.Before(cutoff) {
				continue
			}
			a.handleMessage(ctx, evt)
		}
	}
}

// register installs the read-only event handler. done gets a reason on fatal session events.
func (a *App) register(done chan<- string) {
	ctx := context.Background()
	var once sync.Once
	stop := func(why string) { once.Do(func() { done <- why }) }
	a.cli.AddEventHandler(func(e any) {
		switch evt := e.(type) {
		case *events.Message:
			a.handleMessage(ctx, evt)
		case *events.HistorySync:
			a.handleHistory(ctx, evt)
		case *events.Connected:
			fmt.Println("connected")
			a.startSender() // only with WA_DIGEST_SEND_TO set (send.go); otherwise nothing is ever sent
		case *events.LoggedOut:
			stop("logged out (device removed on the phone?): delete data/session.db and pair again")
		case *events.StreamReplaced:
			stop("stream replaced: another client connected with this same session")
		case *events.TemporaryBan:
			stop("temporary ban from WhatsApp: " + evt.String() + ". Stop and wait")
		case *events.ClientOutdated:
			stop("client outdated: update the whatsmeow version in go.mod")
		}
	})
}
