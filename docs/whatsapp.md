# Get the digest in WhatsApp (advanced, opt-in)

By default wa-digest only reads: the reader has no send path, and digests are files or an answer in Claude Code.
Start there, see that it does what it says, and turn this on only if you want the digest to come back to WhatsApp.

## What it adds

- The reader can send to **one** chat you choose, and nothing else:
  - `WA_DIGEST_SEND_TO=self`: your own "Message yourself" chat (simplest).
  - `WA_DIGEST_SEND_TO=<id>@g.us`: a group you created for it, for example a group with only you in it.
    A person's number is refused on purpose.
- `run.py --whatsapp` queues each digest (the written part, and the voice note if there is one) in `data/outbox/`;
  the running reader sends it there.
- `digest/listen.py` answers requests you write in that chat:

| You write | You get |
|---|---|
| `digest` | all categories, since the last digest |
| `digest family` | one category (its key, or the first word of its title) |
| `digest family today` | since midnight |
| `digest work 6` | the last 6 hours |
| `digest interests 3 days` | the last 3 days |

Hebrew works too: `תקציר`, `היום`, `ימים`.

## Turn it on

```sh
# 1. Run the reader with a delivery chat (stop the plain `wa-reader run` first)
WA_DIGEST_SEND_TO=self reader/wa-reader run

# 2. A digest now, sent to that chat
python3 digest/run.py --voice --whatsapp

# 3. Requests from WhatsApp (keep it running next to the reader)
python3 digest/listen.py --voice
```

For a group: create it on your phone, write one message in it so the reader stores it, find its id with
`reader/wa-reader groups`, then use `WA_DIGEST_SEND_TO=<that id>`.

Every morning: add `--whatsapp` to the line in `examples/digest.plist` (or the cron line), and keep the reader and
`listen.py` running (launchd `KeepAlive`, or a terminal you leave open).

Voice notes need `ffmpeg` (WhatsApp plays voice notes as ogg/opus); without it you get the text only.

## What to know first

- **It now sends, so it is a little less quiet.** It still never shows "online", never marks anything read and can
  only address the one chat you set. A read-only reader is the quietest; this is the next step up.
- **Only your own messages count as requests**, and only a message that is a request (`digest ...`), not one that
  mentions the word. The digest's own posts are logged in `data/sent_ids.txt` and ignored.
- **The same session file is still your account.** Protect `data/` like a password; log the device out from the
  phone to cut it off.
- **Unofficial client.** WhatsApp's terms don't cover it. Use it on your own account, at your own risk.
