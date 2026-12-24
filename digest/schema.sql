-- Same tables the reader (reader/store.go) creates.
CREATE TABLE IF NOT EXISTS messages (
	id TEXT NOT NULL, chat_jid TEXT NOT NULL, sender_jid TEXT NOT NULL, sender_name TEXT NOT NULL DEFAULT '',
	from_me INTEGER NOT NULL, ts INTEGER NOT NULL, text TEXT NOT NULL DEFAULT '', has_media INTEGER NOT NULL DEFAULT 0,
	quoted_id TEXT NOT NULL DEFAULT '', PRIMARY KEY (chat_jid, id)
);
CREATE INDEX IF NOT EXISTS messages_ts ON messages(ts);
CREATE TABLE IF NOT EXISTS contacts (jid TEXT PRIMARY KEY, push_name TEXT NOT NULL DEFAULT '', saved_name TEXT NOT NULL DEFAULT '');
