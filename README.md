# wa-digest

**Too many WhatsApp groups? Get a digest per area of your life (family, neighbourhood, interests, work), as text and as a short voice note: every morning, or whenever you ask.**

```
phone ──linked device──▶ reader (Go, read-only) ──▶ wa.db (SQLite, on your machine)
                                                          │
                          categories.json ──▶ export ─────┤
                                                          ▼
                                     Claude (claude -p) ──▶ digest per category (.md)
                                                          ▼
                                                 TTS ──▶ voice note (.m4a)
```

- **Read-only by default.** The reader links to your WhatsApp as a device (like WhatsApp Web) and only stores messages.
  It has no send path, sends no read receipts and never shows you online. Opt-in: the digest can come back to one chat
  you choose, with requests like `digest family today` ([docs/whatsapp.md](docs/whatsapp.md)).
- **Merges groups.** The parents' group, the family chat and the weekly schedule are one story: "what do I need to do
  tomorrow". You put chats into categories and get one digest per category, with to-dos first.
- **Local first.** Messages stay in a SQLite file on your machine. Only the export of the categories you run goes to
  the LLM you choose (Claude through the Claude Code CLI by default).
- **Try it without a phone.** `demo/` has a fictional database: 14 made-up chats (13 groups and one private chat), ~200 messages.

## How it works: the principles

1. **Read, never write (by default).** The reader is a linked device with no send path: no messages, no read receipts, no "online". If it can't send, it can't embarrass you. Delivery to WhatsApp is an opt-in extra that can address one chat you choose ([docs/whatsapp.md](docs/whatsapp.md)).
2. **Merge by area of life, not by group.** The parents' group, the family chat and the weekly schedule are one story. One digest per area puts the thing you have to do on the first line.
3. **To-dos first, then threads, then links.** A digest you read in 30 seconds while making coffee.
4. **Local first, honest about the cloud.** Messages stay in a SQLite file on your machine. Only the export of the categories you run goes to the LLM.
5. **Nothing slips by silently.** Every run reports groups that have messages but sit in no category (`UNMAPPED`), and the prompt keeps an "Opportunities" section and an "Everything else" line, even when they're empty.

## Prerequisites (from a machine with nothing installed)

Tested from zero on macOS and on a fresh Ubuntu 24.04 server.

| What | macOS | Ubuntu / Linux |
|---|---|---|
| Python 3.10+ | preinstalled, or `brew install python` | preinstalled (`python3 --version`) |
| Claude Code (`claude`) | `curl -fsSL https://claude.ai/install.sh \| bash`, then run `claude` once to sign in | same |
| Go 1.27+ (only for your own WhatsApp) | `brew install go`, or the installer from go.dev | `curl -LO https://go.dev/dl/go1.27.0.linux-amd64.tar.gz` (or `-arm64`), `sudo tar -C /usr/local -xzf go1.27.0.linux-*.tar.gz`, add `/usr/local/go/bin` to PATH |
| Voice (optional) | built in (`say`, Hebrew voice Carmit) | `sudo apt install espeak-ng`, then `export WA_DIGEST_TTS='espeak-ng -v he -w {out} {text}' WA_DIGEST_AUDIO_EXT=wav` |
| Tests (optional) | `uvx pytest tests -q` (uv from astral.sh) | same |

Claude Code can sign in with a Claude account or an Anthropic API key, or use Amazon Bedrock (`CLAUDE_CODE_USE_BEDROCK=1`, AWS credentials, `AWS_REGION`). Any other command that reads a prompt on stdin also works: set `WA_DIGEST_LLM`.

## Try the demo (2 minutes, no WhatsApp needed)

Needs Python 3.10+ and Claude Code (see Prerequisites). On Linux, drop `--voice` or set a TTS first.

```sh
python3 digest/fake_data.py demo/wa.db
python3 digest/run.py --db demo/wa.db --categories demo/categories.json --hours 48 --out demo/out --voice
```

The same demo in English (chats, digests and voice):

```sh
python3 digest/fake_data.py demo/wa.db --lang en
python3 digest/run.py --db demo/wa.db --categories demo/categories_en.json --hours 48 --out demo/out_en --lang English --voice
```

You get `demo/out/<category>.md` (text) and an audio file per category (`.m4a` with macOS `say`, `.wav` with espeak-ng). Sample output:

```
**ביום שישי עד 08:00: מגש פירות חתוכים (בינוני) לכיתה של נועם 🍉**

*לעשות*
• שישי עד 08:00: להביא מגש פירות חתוכים לחגיגת ילדי דצמבר. מיכל ביקשה בקבוצת ב׳2, ודנה הזכירה.
• עכשיו: להתקשר לדנה מהסופר, יש לה עוד כמה דברים להוסיף.
...
```

The run also prints `UNMAPPED ...` for a group that has messages but is in no category, so a new group never slips by. Private chats are left out of that warning; add the ones you want to a category.

## Use it on your own WhatsApp

1. **Build the reader** (Go 1.27+, pure Go, no cgo):
   ```sh
   cd reader && go build -o wa-reader . && cd ..
   ```
2. **Link it**: read [docs/linking.md](docs/linking.md) first (what it can see, where the keys live, the risks). Then:
   ```sh
   reader/wa-reader pair          # scan the QR: WhatsApp > Settings > Linked devices > Link a device
   ```
   It stays connected and stores messages in `data/wa.db`. Next time: `reader/wa-reader run`
   (or run it at login with launchd/systemd).
3. **Write your categories**: `reader/wa-reader groups` lists the groups it has seen (jid, name, count).
   Copy `demo/categories.json` to `categories.json` and put each chat under a category (or under `skip`).
   Private chats work too (`9725XXXXXXXX@s.whatsapp.net`).
4. **Get a digest**:
   - on demand, from the terminal: `python3 digest/run.py --db data/wa.db --categories categories.json --hours 24 --voice` (digests land in `data/digests/`, inside the owner-only folder)
   - on demand, from Claude Code in this folder: `/digest family 48`
   - every morning: [examples/digest.plist](examples/digest.plist) (macOS) or the cron line in it.

## Settings

| Env var | Default | What |
|---|---|---|
| `WA_DIGEST_DATA` | `./data` | where the reader keeps `session.db` and `wa.db` |
| `WA_DIGEST_LLM` | `claude -p --tools '' --strict-mcp-config` | any command that reads a prompt on stdin and prints the answer. Keep it tool-less: group messages are untrusted input |
| `WA_DIGEST_USE_API_KEY` | unset | set to `1` to let an exported `ANTHROPIC_API_KEY` reach the summarizer (by default it's removed, so your claude.ai login is used) |
| `WA_DIGEST_TTS` | macOS `say -v Carmit ...` (none on Linux) | any command with `{text}` and `{out}`, e.g. `espeak-ng -v he -w {out} {text}` |
| `WA_DIGEST_AUDIO_EXT` | `m4a` | extension of the audio file (`wav` for espeak-ng) |

The digest format lives in [prompts/digest.md](prompts/digest.md): change the language, the length or the order there.

## Layout

```
reader/     Go linked device: pair, run, groups (read-only; opt-in sender in send.go)
digest/     export.py, summarize.py, speak.py, run.py, listen.py (opt-in), fake_data.py
prompts/    the digest prompt
demo/       fictional categories (+ wa.db after fake_data.py)
docs/       linking.md: how linking works, keys, risks
.claude/    /digest slash command for Claude Code
tests/      end-to-end test on fictional data (pytest)
```

## Where the digest arrives

By default the reader can't send, on purpose. So a digest is **files** (`data/digests/<date>/<category>.md` + an audio file) or an **answer in Claude Code** (`/digest`). The simplest safe way to have it on your phone: copy the `.md` and audio files into a folder your phone syncs (iCloud Drive, Google Drive, Dropbox). Don't point `--out` itself there: it also keeps the raw export `.txt`, which is your messages.

**Advanced, opt-in: get it in WhatsApp.** Once you trust it, the reader can send each digest (text, and the voice note) to one chat you choose: your own "Message yourself" chat, or a group you made for it. You can also ask from there: `digest family today`, `digest work 6`. Nothing else can be addressed, and it stays off unless you set `WA_DIGEST_SEND_TO`. See [docs/whatsapp.md](docs/whatsapp.md).

## Not built

- Reading photos and voice notes (only captions are stored).

## Credits

[whatsmeow](https://github.com/tulir/whatsmeow) (MPL-2.0) does the WhatsApp protocol. This is not an official WhatsApp
product, and it's not affiliated with WhatsApp or Meta. MIT license.
