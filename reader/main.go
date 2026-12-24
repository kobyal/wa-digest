// wa-reader: a read-only WhatsApp linked device that stores your group and private messages in a local SQLite file.
//
// It never sends a message, never marks anything read and never shows you as online.
// Commands:
//
//	wa-reader pair [--phone 9725XXXXXXXX]   link this program as a device (QR, or 8-character code)
//	wa-reader run                           stay connected and store new messages
//	wa-reader groups                        list the groups seen so far (jid, name, messages)
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"

	"go.mau.fi/whatsmeow"
	"rsc.io/qr"
)

func main() {
	syscall.Umask(0o077) // everything we create is owner-only
	if len(os.Args) < 2 {
		usage()
	}
	var err error
	switch os.Args[1] {
	case "pair":
		err = cmdPair(os.Args[2:])
	case "run":
		err = cmdRun()
	case "groups":
		err = cmdGroups()
	default:
		usage()
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "wa-reader:", err)
		os.Exit(1)
	}
}

func usage() {
	fmt.Fprintln(os.Stderr, `usage:
  wa-reader pair [--phone 9725XXXXXXXX]
  wa-reader run
  wa-reader groups`)
	os.Exit(2)
}

func cmdRun() error {
	a, err := openApp()
	if err != nil {
		return err
	}
	defer a.Close()
	if a.cli.Store.ID == nil {
		return errors.New("not paired yet: run `wa-reader pair` first")
	}
	done := make(chan string, 1)
	a.register(done)
	return serve(a, done)
}

func cmdPair(args []string) error {
	fs := flag.NewFlagSet("pair", flag.ExitOnError)
	phone := fs.String("phone", "", "pair with an 8-character code instead of a QR: international number, digits only")
	fs.Parse(args)

	a, err := openApp()
	if err != nil {
		return err
	}
	defer a.Close()
	if a.cli.Store.ID != nil {
		return fmt.Errorf("already paired as %s; to re-pair, log the device out on the phone and delete %s",
			a.cli.Store.ID, filepath.Join(a.dir, "session.db"))
	}
	done := make(chan string, 1)
	a.register(done) // so the first history sync after pairing is stored

	qrChan, err := a.cli.GetQRChannel(context.Background())
	if err != nil {
		return err
	}
	if err := a.cli.Connect(); err != nil {
		return err
	}
	pngPath := filepath.Join(a.dir, "pair-qr.png")
	defer os.Remove(pngPath)
	// Ctrl-C / kill while the QR is showing: don't leave the QR image behind.
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, os.Interrupt, syscall.SIGTERM)
	go func() {
		<-sig
		os.Remove(pngPath)
		os.Exit(130)
	}()
	codeShown := false
	for item := range qrChan {
		switch item.Event {
		case whatsmeow.QRChannelEventCode:
			if *phone != "" {
				if codeShown {
					continue
				}
				code, err := a.cli.PairPhone(context.Background(), *phone, true, whatsmeow.PairClientChrome, "Chrome (Mac OS)")
				if err != nil {
					return fmt.Errorf("pair by phone: %w", err)
				}
				codeShown = true
				fmt.Printf("On the phone: WhatsApp > Linked devices > Link a device > Link with phone number instead\nEnter code: %s\n", code)
				continue
			}
			if err := writeQR(item.Code, pngPath); err != nil {
				return err
			}
			fmt.Printf("Scan with WhatsApp > Linked devices > Link a device (also saved as %s). Expires in %s.\n", pngPath, item.Timeout)
		case "success":
			os.Remove(pngPath)
			fmt.Println("paired. Staying connected (Ctrl-C to stop; next time use `wa-reader run`).")
			return serve(a, done)
		default:
			if item.Error != nil {
				return fmt.Errorf("pairing failed: %s: %w", item.Event, item.Error)
			}
			return fmt.Errorf("pairing ended: %s", item.Event)
		}
	}
	return errors.New("pairing channel closed")
}

// serve connects (unless already connected) and blocks until Ctrl-C/SIGTERM or a fatal session event.
func serve(a *App, done chan string) error {
	if !a.cli.IsConnected() {
		if err := a.cli.Connect(); err != nil {
			return err
		}
	}
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, os.Interrupt, syscall.SIGTERM)
	var reason string
	select {
	case s := <-sig:
		reason = "signal " + s.String()
	case reason = <-done:
	}
	fmt.Printf("stopping: %s (stored %d messages this session)\n", reason, a.stored.Load())
	return nil
}

func cmdGroups() error {
	dir, err := ensureDataDir()
	if err != nil {
		return err
	}
	m, err := openMsgDB(filepath.Join(dir, "wa.db"))
	if err != nil {
		return err
	}
	defer m.Close()
	rows, err := m.db.Query(`SELECT m.chat_jid, COALESCE(c.push_name, ''), COUNT(*), MAX(m.ts)
		FROM messages m LEFT JOIN contacts c ON c.jid = m.chat_jid
		WHERE m.chat_jid LIKE '%@g.us' GROUP BY m.chat_jid ORDER BY MAX(m.ts) DESC`)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var jid, name string
		var n, last int64
		if err := rows.Scan(&jid, &name, &n, &last); err != nil {
			return err
		}
		fmt.Printf("%s\t%s\t%d\n", jid, name, n)
	}
	return rows.Err()
}

// writeQR prints the code as a QR in the terminal (half-block characters) and saves a PNG.
func writeQR(code, pngPath string) error {
	c, err := qr.Encode(code, qr.L)
	if err != nil {
		return err
	}
	if err := os.WriteFile(pngPath, c.PNG(), 0o600); err != nil {
		return err
	}
	const quiet = 2
	var b strings.Builder
	for y := -quiet; y < c.Size+quiet; y += 2 {
		for x := -quiet; x < c.Size+quiet; x++ {
			top, bot := c.Black(x, y), c.Black(x, y+1)
			switch {
			case top && bot:
				b.WriteString(" ")
			case top:
				b.WriteString("▄")
			case bot:
				b.WriteString("▀")
			default:
				b.WriteString("█")
			}
		}
		b.WriteString("\n")
	}
	fmt.Print(b.String())
	return nil
}
