package main

import (
	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
)

// Record is one row of the messages table.
type Record struct {
	ID        string
	ChatJID   string
	SenderJID string
	FromMe    bool
	TS        int64
	Text      string
	HasMedia  bool
	QuotedID  string
}

// isDMChat reports whether a chat JID is a 1:1 chat with a person (not status, a newsletter, a bot or a broadcast list).
func isDMChat(jid types.JID) bool {
	switch jid.Server {
	case types.DefaultUserServer, types.HiddenUserServer:
	default:
		return false
	}
	return jid.User != "" && jid.ToNonAD() != types.PSAJID && !jid.IsBot()
}

// msgContent pulls the text, a media flag and the quoted message id out of a message.
// Reactions, polls, calls and protocol messages return ok=false. Media is never downloaded: only the caption is kept.
func msgContent(m *waE2E.Message) (text string, hasMedia bool, quotedID string, ok bool) {
	if m == nil {
		return "", false, "", false
	}
	var ci *waE2E.ContextInfo
	switch {
	case m.GetConversation() != "":
		text = m.GetConversation()
	case m.GetExtendedTextMessage() != nil:
		text = m.GetExtendedTextMessage().GetText()
		ci = m.GetExtendedTextMessage().GetContextInfo()
	case m.GetImageMessage() != nil:
		text, hasMedia = m.GetImageMessage().GetCaption(), true
		ci = m.GetImageMessage().GetContextInfo()
	case m.GetVideoMessage() != nil:
		text, hasMedia = m.GetVideoMessage().GetCaption(), true
		ci = m.GetVideoMessage().GetContextInfo()
	case m.GetDocumentMessage() != nil:
		text, hasMedia = m.GetDocumentMessage().GetCaption(), true
		ci = m.GetDocumentMessage().GetContextInfo()
	case m.GetAudioMessage() != nil:
		text, hasMedia = "[voice note]", true
		ci = m.GetAudioMessage().GetContextInfo()
	}
	if text == "" && !hasMedia {
		return "", false, "", false
	}
	return text, hasMedia, ci.GetStanzaID(), true
}

// toRecord turns a message event into a Record. chat and sender come in already normalised.
func toRecord(evt *events.Message, chat, sender types.JID) (Record, bool) {
	text, hasMedia, quoted, ok := msgContent(evt.Message)
	if !ok {
		return Record{}, false
	}
	return Record{
		ID:        evt.Info.ID,
		ChatJID:   chat.String(),
		SenderJID: sender.String(),
		FromMe:    evt.Info.IsFromMe,
		TS:        evt.Info.Timestamp.Unix(),
		Text:      text,
		HasMedia:  hasMedia,
		QuotedID:  quoted,
	}, true
}

// editOf returns the target id and new text if the message edits or deletes an earlier one.
func editOf(m *waE2E.Message) (targetID, newText string, ok bool) {
	pm := m.GetProtocolMessage()
	if pm != nil && pm.GetType() == waE2E.ProtocolMessage_REVOKE && pm.GetKey().GetID() != "" {
		return pm.GetKey().GetID(), "[deleted]", true
	}
	if pm == nil || pm.GetType() != waE2E.ProtocolMessage_MESSAGE_EDIT {
		return "", "", false
	}
	text, _, _, ok := msgContent(pm.GetEditedMessage())
	if !ok || pm.GetKey().GetID() == "" {
		return "", "", false
	}
	return pm.GetKey().GetID(), text, true
}
