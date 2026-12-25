"""One digest run: export -> summarize -> (optional) speak, for every category or just one.

Usage:
  python3 digest/run.py --db data/wa.db --categories categories.json --hours 24
  python3 digest/run.py --db data/wa.db --categories categories.json --only family --hours 48 --voice
Writes data/digests/<date-time>/<category>.{txt,md,m4a}.
"""
import argparse
import os
import time

from export import export
from speak import speak
from summarize import summarize

p = argparse.ArgumentParser()
p.add_argument("--db", default="data/wa.db")
p.add_argument("--categories", default="categories.json")
p.add_argument("--hours", type=float, default=24)
p.add_argument("--only", help="one category key")
p.add_argument("--lang", default="Hebrew")
p.add_argument("--voice", action="store_true", help="also make an audio file per category")
p.add_argument("--out", default=os.path.join("data", "digests", time.strftime("%Y-%m-%d_%H%M")))
a = p.parse_args()

counts, unmapped = export(a.db, a.categories, a.out, a.hours)
for jid, n in unmapped:
    print(f"UNMAPPED {jid} ({n} messages): add it to a category or to skip")
for key, n in counts.items():
    if a.only and key != a.only:
        continue
    md = os.path.join(a.out, f"{key}.md")
    print(f"== {key} ({n} messages)")
    print(summarize(os.path.join(a.out, f"{key}.txt"), md, a.lang, os.environ.get("WA_DIGEST_LLM", "claude -p")))
    if a.voice and n:
        try:
            print("voice:", speak(md, os.path.join(a.out, f"{key}.{os.environ.get('WA_DIGEST_AUDIO_EXT', 'm4a')}"), a.lang))
        except Exception as e:  # a stuck or missing voice must not cost the other categories their digest
            print(f"voice failed for {key}: {e}")
print("saved in", a.out)
