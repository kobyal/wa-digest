package main

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	"google.golang.org/protobuf/proto"
)

// Opt-in delivery (off by default). With WA_DIGEST_SEND_TO set, the reader sends the digest files that run.py
// --whatsapp queues in data/outbox/ to ONE chat:
//
//	WA_DIGEST_SEND_TO=self            your own "Message yourself" chat
//	WA_DIGEST_SEND_TO=<id>@g.us       a group you created for it (only you in it, or people you chose)
//
// Nothing else can be addressed, and without the variable there is no send path at all (the default).
// Every sent message id goes to data/sent_ids.txt, so digest/listen.py never takes our own posts for your requests.

var sendOnce sync.Once

func sendTarget(a *App) (types.JID, bool) {
	v := strings.TrimSpace(os.Getenv("WA_DIGEST_SEND_TO"))
	switch {
	case v == "":
		return types.EmptyJID, false
	case v == "self":
		if a.cli.Store.ID == nil {
			return types.EmptyJID, false
		}
		return a.cli.Store.ID.ToNonAD(), true
	case strings.HasSuffix(v, "@g.us"):
		j, err := types.ParseJID(v)
		return j, err == nil
	}
	return types.EmptyJID, false // anything else (a person's number) is refused on purpose
}

type outJob struct {
	Texts []string `json:"texts"`
	Files []string `json:"files"` // .ogg = voice note; must be under the data dir
}

func (a *App) startSender() {
	to, ok := sendTarget(a)
	if !ok {
		return
	}
	sendOnce.Do(func() {
		_ = os.WriteFile(filepath.Join(a.dir, "send_target.txt"), []byte(to.String()+"\n"), 0o600)
		go a.sendLoop(to)
	})
}

func (a *App) sendLoop(to types.JID) {
	box := filepath.Join(a.dir, "outbox")
	_ = os.MkdirAll(box, 0o700)
	for {
		jobs, _ := filepath.Glob(filepath.Join(box, "*.json"))
		sort.Strings(jobs)
		for _, f := range jobs {
			if !a.cli.IsConnected() {
				break
			}
			var j outJob
			b, err := os.ReadFile(f)
			if err == nil {
				err = json.Unmarshal(b, &j)
			}
			if err != nil {
				_ = os.Rename(f, f+".failed")
				continue
			}
			if a.sendOne(to, j) {
				_ = os.Rename(f, f+".sent")
			}
		}
		time.Sleep(3 * time.Second)
	}
}

func (a *App) sendOne(to types.JID, j outJob) bool {
	for _, t := range j.Texts {
		ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
		resp, err := a.cli.SendMessage(ctx, to, &waE2E.Message{Conversation: proto.String(t)})
		cancel()
		if err != nil {
			return false // retried on the next scan
		}
		a.logSent(string(resp.ID))
	}
	root, _ := filepath.Abs(a.dir)
	for _, p := range j.Files {
		abs, err := filepath.Abs(p)
		if err != nil || !strings.HasPrefix(abs, root+string(os.PathSeparator)) || !strings.HasSuffix(abs, ".ogg") {
			continue
		}
		data, err := os.ReadFile(abs)
		if err != nil {
			continue
		}
		ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
		up, err := a.cli.Upload(ctx, data, whatsmeow.MediaAudio)
		if err != nil {
			cancel()
			return false
		}
		resp, err := a.cli.SendMessage(ctx, to, &waE2E.Message{AudioMessage: &waE2E.AudioMessage{
			Mimetype: proto.String("audio/ogg; codecs=opus"), PTT: proto.Bool(true),
			URL: proto.String(up.URL), DirectPath: proto.String(up.DirectPath), MediaKey: up.MediaKey,
			FileEncSHA256: up.FileEncSHA256, FileSHA256: up.FileSHA256, FileLength: proto.Uint64(up.FileLength)}})
		cancel()
		if err != nil {
			return false
		}
		a.logSent(string(resp.ID))
	}
	return true
}

func (a *App) logSent(id string) {
	f, err := os.OpenFile(filepath.Join(a.dir, "sent_ids.txt"), os.O_WRONLY|os.O_CREATE|os.O_APPEND, 0o600)
	if err == nil {
		_, _ = f.WriteString(id + "\n")
		f.Close()
	}
}
