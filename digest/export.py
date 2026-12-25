"""Dump recent messages per category from wa.db (opened read-only).

Usage: python3 digest/export.py <wa.db> <categories.json> <out_dir> [--hours 24]
Writes <out_dir>/<category>.txt (one line per message, grouped by chat, oldest first)
and prints any group that has messages in the window but is in no category and not skipped. Private chats are
left out of that warning (a real phone has dozens); add the ones you want to a category.
"""
import argparse
import json
import os
import sqlite3
import time


def export(db, cats_file, out_dir, hours=24, now=None):
    now = now or time.time()
    since = now - hours * 3600
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conf = json.load(open(cats_file, encoding="utf-8"))
    os.makedirs(out_dir, exist_ok=True)
    counts = {}
    for key, cat in conf["categories"].items():
        lines, total = [], 0
        for jid, name in cat["chats"].items():
            rows = con.execute(
                "select ts, sender_name, from_me, text, has_media from messages "
                "where chat_jid=? and ts>? order by ts", (jid, since)).fetchall()
            rows = [r for r in rows if r[3].strip() or r[4]]
            if not rows:
                continue
            total += len(rows)
            lines.append(f"\n## {name} ({len(rows)})")
            for ts, sender, me, text, media in rows:
                who = "me" if me else (" ".join(sender.split()) or "?")  # full name: two "Shay"s are two people
                body = " ".join(text.split())[:400] or "[media]"
                lines.append(f"{time.strftime('%a %d.%m %H:%M', time.localtime(ts))} {who}: {body}")
        with open(os.path.join(out_dir, f"{key}.txt"), "w", encoding="utf-8") as f:
            f.write(f"# {cat['title']}: {total} messages, last {hours:g} h\n" + "\n".join(lines) + "\n")
        counts[key] = total
    known = set(conf.get("skip", {})) | {j for c in conf["categories"].values() for j in c["chats"]}
    unmapped = [(j, n) for j, n in con.execute(
        "select chat_jid, count(*) from messages where ts>? and chat_jid like '%@g.us' group by chat_jid", (since,))
        if j not in known]
    return counts, unmapped


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("db")
    p.add_argument("categories")
    p.add_argument("out_dir")
    p.add_argument("--hours", type=float, default=24)
    a = p.parse_args()
    counts, unmapped = export(a.db, a.categories, a.out_dir, a.hours)
    for k, n in counts.items():
        print(f"{k}: {n} messages")
    for jid, n in unmapped:
        print(f"UNMAPPED {jid} ({n} messages): add it to a category or to skip")
