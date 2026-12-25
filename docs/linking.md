# Linking the reader to your WhatsApp

The reader is not a bot and not a WhatsApp Business app. It links to your own account the same way WhatsApp Web or
the desktop app does: as a **linked device**. Your phone stays the main device; the reader is one of the (up to 4)
linked devices, and it shows up on the phone under the name `wa-digest reader`.

It is built on [whatsmeow](https://github.com/tulir/whatsmeow), an open-source Go implementation of the WhatsApp Web
protocol. It is **not an official WhatsApp API**. Read "Risks" below before you link it.

## What happens when you link

1. `wa-reader pair` asks WhatsApp's servers for a pairing code and prints it as a QR in the terminal
   (also saved as `data/pair-qr.png` until pairing ends).
2. On the phone: WhatsApp > Settings > Linked devices > Link a device, and scan it.
   No camera? `wa-reader pair --phone 9725XXXXXXXX`, then on the phone "Link with phone number instead" and type the code.
3. The phone and the reader exchange keys. The reader saves them in `data/session.db`.
4. The phone sends a small history sync (the reader asks for 3 days; the phone decides), then live messages arrive.

## What it can see, and what it does with it

- It receives what any linked device receives: your groups and private chats, as they arrive.
- It stores text, captions, sender name and time in `data/wa.db`. It never downloads photos, videos or voice notes.
- Status updates, channels and broadcast lists are dropped.
- It **sends no messages**, no read receipts (no blue ticks) and no "online" presence. The code has no send path.
  It does ask WhatsApp for group names, and the library acknowledges delivery like any linked device.

## Your keys

`data/session.db` **is** your account for as long as the device is linked: anyone who copies it can read (and, with
other software, send) as you. So:

- `data/` is created `0700`, the files `0600`, and it is git-ignored. Keep it out of iCloud/Dropbox and backups you
  don't control. Use disk encryption (FileVault / BitLocker / LUKS).
- `data/wa.db` holds your messages in plain text. Same protection.

## Unlinking

Phone > WhatsApp > Settings > Linked devices > `wa-digest reader` > Log out. This cuts it off at once, wherever the
session file is. Then delete `data/session.db*`. The reader notices the logout and exits.

## Risks

- WhatsApp's terms don't cover third-party clients. Accounts that send spam through such clients get banned. A client
  that sends no messages, presence or read receipts, and only asks for group names, is much quieter, but the risk is not zero.
  Use it on your own account, at your own risk.
- If WhatsApp changes the protocol, the reader stops (it exits with "client outdated") until whatsmeow is updated.
- The digest step sends the exported text of the chosen chats to the LLM you configure (by default Claude through the
  Claude Code CLI). If that's not OK for a chat, leave the chat out of `categories.json` or put it under `skip`.
