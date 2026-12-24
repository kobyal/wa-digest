package main

import (
	"testing"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	"google.golang.org/protobuf/proto"
)

func TestMsgContent(t *testing.T) {
	text, media, _, ok := msgContent(&waE2E.Message{Conversation: proto.String("fruit platter on Friday")})
	if !ok || media || text != "fruit platter on Friday" {
		t.Fatalf("plain text: got %q %v %v", text, media, ok)
	}
	text, media, _, ok = msgContent(&waE2E.Message{ImageMessage: &waE2E.ImageMessage{Caption: proto.String("menu")}})
	if !ok || !media || text != "menu" {
		t.Fatalf("image caption: got %q %v %v", text, media, ok)
	}
	if _, _, _, ok = msgContent(&waE2E.Message{ReactionMessage: &waE2E.ReactionMessage{Text: proto.String("👍")}}); ok {
		t.Fatal("reactions must not be stored")
	}
}

func TestIsDMChat(t *testing.T) {
	if !isDMChat(types.NewJID("972500000000", types.DefaultUserServer)) {
		t.Fatal("person chat should be a DM")
	}
	for _, j := range []types.JID{types.NewJID("120363000000000000", types.GroupServer), types.StatusBroadcastJID} {
		if isDMChat(j) {
			t.Fatalf("%s is not a DM", j)
		}
	}
}
