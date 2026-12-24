package main

import (
	"database/sql"
	"fmt"
	"io"
	"os"

	"github.com/rs/zerolog"
	_ "modernc.org/sqlite" // pure-Go SQLite, registers driver "sqlite"
)

const schema = `
CREATE TABLE IF NOT EXISTS messages (
	id          TEXT    NOT NULL,
	chat_jid    TEXT    NOT NULL,
	sender_jid  TEXT    NOT NULL,
	sender_name TEXT    NOT NULL DEFAULT '',
	from_me     INTEGER NOT NULL,
	ts          INTEGER NOT NULL,
	text        TEXT    NOT NULL DEFAULT '',
	has_media   INTEGER NOT NULL DEFAULT 0,
	quoted_id   TEXT    NOT NULL DEFAULT '',
	PRIMARY KEY (chat_jid, id)
);
CREATE INDEX IF NOT EXISTS messages_ts ON messages(ts);
CREATE TABLE IF NOT EXISTS contacts (
	jid        TEXT PRIMARY KEY,
	push_name  TEXT NOT NULL DEFAULT '',
	saved_name TEXT NOT NULL DEFAULT ''
);`

func newLogger(w io.Writer) zerolog.Logger {
	return zerolog.New(w).With().Timestamp().Logger().Level(zerolog.InfoLevel)
}

// openPrivateSQLite creates the file 0600 if missing and opens it with WAL and a busy timeout,
// so the digest scripts can read while the reader writes.
func openPrivateSQLite(path string) (*sql.DB, error) {
	f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE, 0o600)
	if err != nil {
		return nil, err
	}
	f.Close()
	db, err := sql.Open("sqlite", "file:"+path+"?_pragma=foreign_keys(1)&_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)")
	if err != nil {
		return nil, err
	}
	if err := db.Ping(); err != nil {
		db.Close()
		return nil, err
	}
	return db, nil
}

type MsgDB struct{ db *sql.DB }

func openMsgDB(path string) (*MsgDB, error) {
	db, err := openPrivateSQLite(path)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(schema); err != nil {
		db.Close()
		return nil, fmt.Errorf("schema: %w", err)
	}
	return &MsgDB{db: db}, nil
}

func (m *MsgDB) Close() error { return m.db.Close() }

// InsertMessage stores a record; duplicates (same chat+id, e.g. live + history sync) are ignored.
func (m *MsgDB) InsertMessage(r Record, senderName string) error {
	_, err := m.db.Exec(`INSERT OR IGNORE INTO messages
		(id, chat_jid, sender_jid, sender_name, from_me, ts, text, has_media, quoted_id)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		r.ID, r.ChatJID, r.SenderJID, senderName, r.FromMe, r.TS, r.Text, r.HasMedia, r.QuotedID)
	return err
}

// EditText replaces the text of an edited (or deleted-for-everyone) message.
func (m *MsgDB) EditText(chat, id, text string) error {
	_, err := m.db.Exec(`UPDATE messages SET text = ? WHERE chat_jid = ? AND id = ?`, text, chat, id)
	return err
}

// UpsertContact stores a push name (for a person) or a subject (for a group).
func (m *MsgDB) UpsertContact(jid, pushName string) error {
	_, err := m.db.Exec(`INSERT INTO contacts (jid, push_name) VALUES (?, ?)
		ON CONFLICT(jid) DO UPDATE SET push_name = excluded.push_name`, jid, pushName)
	return err
}
