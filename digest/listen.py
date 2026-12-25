"""Digests on request from WhatsApp (opt-in, needs the reader running with WA_DIGEST_SEND_TO, see docs/whatsapp.md).

Write in the delivery chat (your "Message yourself" chat or your digest group):
  digest                 all categories, since the last digest     (also: תקציר)
  digest family          one category: its key or the first word of its title
  digest family today    since midnight                            (also: היום)
  digest work 6          the last 6 hours
  digest ai 3 days       the last 3 days                           (also: ימים)
The answer arrives in the same chat a few minutes later. Only your own messages there count; the digest's own posts
(ids in data/sent_ids.txt) are ignored.

Usage: python3 digest/listen.py [--db data/wa.db] [--categories categories.json] [--voice]
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

REQ = re.compile(r"^\s*(?:digest|תקציר)(?:\s+(?!\d|today\b|היום)(\S+))?(?:\s+(today|היום|\d+)\s*(days?|ימים|יום|hours?|h|שעות|שעה)?)?\s*$",
                 re.IGNORECASE)


def parse(text, cats):
    """'digest family today' -> ['--only', 'family', '--today'], or None if it isn't a request."""
    m = REQ.match(text or "")
    if not m:
        return None
    args = []
    if m.group(1):
        word = m.group(1).lower()
        key = next((k for k, c in cats.items() if word in (k.lower(), c["title"].split()[0].strip(",").lower())), None)
        if not key:
            return None
        args += ["--only", key]
    if m.group(2) in ("today", "היום") or (m.group(2) or "").lower() == "today":
        args.append("--today")
    elif m.group(2):
        n = float(m.group(2))
        args += ["--hours", str(n * 24 if (m.group(3) or "").lower().startswith(("day", "י")) else n)]
    else:
        args.append("--since-last")
    return args


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/wa.db")
    p.add_argument("--categories", default="categories.json")
    p.add_argument("--voice", action="store_true")
    a = p.parse_args()
    data = os.path.dirname(os.path.abspath(a.db))
    try:
        target = open(os.path.join(data, "send_target.txt")).read().strip()
    except OSError:
        sys.exit("no delivery chat yet: start the reader with WA_DIGEST_SEND_TO set (docs/whatsapp.md)")
    cats = json.load(open(a.categories, encoding="utf-8"))["categories"]
    since = int(time.time())
    run = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run.py")
    print(f"listening in {target}")
    while True:
        con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
        rows = con.execute("select id, ts, text from messages where chat_jid=? and from_me=1 and ts>? order by ts",
                           (target, since)).fetchall()
        con.close()
        try:
            mine = set(open(os.path.join(data, "sent_ids.txt")).read().split())
        except OSError:
            mine = set()
        for mid, ts, text in rows:
            since = max(since, ts)
            args = None if mid in mine else parse(text, cats)
            if args is not None:
                print("request:", text)
                subprocess.run([sys.executable, run, "--db", a.db, "--categories", a.categories, "--whatsapp"]
                               + (["--voice"] if a.voice else []) + args)
        time.sleep(10)


if __name__ == "__main__":
    main()
