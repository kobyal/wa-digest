import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "digest"))

from fake_data import build  # noqa: E402
from listen import parse  # noqa: E402

CATS = json.load(open(os.path.join(ROOT, "demo", "categories_en.json"), encoding="utf-8"))["categories"]


def test_parse_requests():
    assert parse("digest", CATS) == ["--since-last"]
    assert parse("Digest family today", CATS) == ["--only", "family", "--today"]
    assert parse("תקציר work 6", CATS) == ["--only", "work", "--hours", "6.0"]
    assert parse("digest interests 3 days", CATS) == ["--only", "interests", "--hours", "72.0"]
    assert parse("digest Building", CATS) == ["--only", "home", "--since-last"]  # first word of the title
    assert parse("digest nosuchthing", CATS) is None
    assert parse("can you send me the digest later?", CATS) is None  # only a message that IS a request


def test_run_queues_for_whatsapp(tmp_path):
    db = tmp_path / "wa.db"
    build(str(db), lang="en")
    env = dict(os.environ, WA_DIGEST_LLM="cat")  # no model needed: the "summary" is the export itself
    r = subprocess.run([sys.executable, os.path.join(ROOT, "digest", "run.py"), "--db", str(db),
                        "--categories", os.path.join(ROOT, "demo", "categories_en.json"), "--only", "family",
                        "--today", "--whatsapp", "--out", str(tmp_path / "out")], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    jobs = list((tmp_path / "outbox").glob("*-family.json"))
    assert len(jobs) == 1
    job = json.load(open(jobs[0], encoding="utf-8"))
    assert job["texts"][0].startswith("📬 wa-digest · Family, kindergarten and school · today")
    assert json.load(open(tmp_path / "last_run.json"))["family"] > 0
