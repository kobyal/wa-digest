"""One digest run: export -> summarize -> (optional) speak, for every category or just one.

Usage:
  python3 digest/run.py --db data/wa.db --categories categories.json --hours 24
  python3 digest/run.py --db data/wa.db --categories categories.json --only family --hours 48 --voice
  python3 digest/run.py --only family --today            # since midnight
  python3 digest/run.py --since-last                     # since the last digest of each category (24 h the first time)
  python3 digest/run.py --voice --whatsapp               # also queue it for WhatsApp (opt-in, see docs/whatsapp.md)
Writes data/digests/<date-time>/<category>.{txt,md,m4a}.
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import time

from export import export
from speak import speak
from summarize import DEFAULT_CMD, summarize

p = argparse.ArgumentParser()
p.add_argument("--db", default="data/wa.db")
p.add_argument("--categories", default="categories.json")
p.add_argument("--hours", type=float, default=24)
p.add_argument("--today", action="store_true", help="since midnight instead of --hours")
p.add_argument("--since-last", action="store_true", help="since the last digest of that category (max 72 h)")
p.add_argument("--only", help="one category key")
p.add_argument("--lang", default="Hebrew")
p.add_argument("--voice", action="store_true", help="also make an audio file per category")
p.add_argument("--whatsapp", action="store_true", help="queue each digest for the reader to send (needs WA_DIGEST_SEND_TO)")
p.add_argument("--out", default=os.path.join("data", "digests", time.strftime("%Y-%m-%d_%H%M")))
a = p.parse_args()

data_dir = os.path.dirname(os.path.abspath(a.db))
last_file = os.path.join(data_dir, "last_run.json")
try:
    last = json.load(open(last_file))
except (OSError, ValueError):
    last = {}
cats = json.load(open(a.categories, encoding="utf-8"))["categories"]
keys = [a.only] if a.only else list(cats)

hours, label = a.hours, f"{a.hours:g} h"
if a.today:
    now = datetime.datetime.now()
    hours = max(0.5, (now - now.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds() / 3600)
    label = "today"
elif a.since_last and all(k in last for k in keys):
    hours = min(72.0, max(1.0, (time.time() - min(last[k] for k in keys)) / 3600))
    label = f"since the last digest ({hours:.0f} h)"


def queue_whatsapp(key, md, audio):
    """Write one job for the reader's opt-in sender: the written digest, then the voice note (.ogg) if there is one."""
    written = open(md, encoding="utf-8").read().split("\n---", 1)[0].strip()
    files = []
    if audio and os.path.exists(audio):
        ogg = os.path.splitext(audio)[0] + ".ogg"
        if not audio.endswith(".ogg") and shutil.which("ffmpeg"):  # WhatsApp voice notes are ogg/opus
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", audio, "-c:a", "libopus", "-b:a", "32k",
                            "-ac", "1", ogg], check=False)
        if os.path.exists(ogg):
            files.append(os.path.abspath(ogg))
    box = os.path.join(data_dir, "outbox")
    os.makedirs(box, exist_ok=True)
    job = os.path.join(box, f"{int(time.time() * 1000)}-{key}.json")
    with open(job + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"texts": [f"📬 wa-digest · {cats[key]['title']} · {label}\n\n{written}"], "files": files}, f,
                  ensure_ascii=False)
    os.rename(job + ".tmp", job)
    return job


counts, unmapped = export(a.db, a.categories, a.out, hours)
for jid, n in unmapped:
    print(f"UNMAPPED {jid} ({n} messages): add it to a category or to skip")
for key, n in counts.items():
    if a.only and key != a.only:
        continue
    md = os.path.join(a.out, f"{key}.md")
    print(f"== {key} ({n} messages)")
    print(summarize(os.path.join(a.out, f"{key}.txt"), md, a.lang, os.environ.get("WA_DIGEST_LLM", DEFAULT_CMD)))
    audio = None
    if a.voice and n:
        try:
            audio = speak(md, os.path.join(a.out, f"{key}.{os.environ.get('WA_DIGEST_AUDIO_EXT', 'm4a')}"), a.lang)
            print("voice:", audio)
        except Exception as e:  # a stuck or missing voice must not cost the other categories their digest
            print(f"voice failed for {key}: {e}")
    if a.whatsapp:
        print("queued for WhatsApp:", queue_whatsapp(key, md, audio))
    last[key] = int(time.time())
json.dump(last, open(last_file, "w"))
print("saved in", a.out)
