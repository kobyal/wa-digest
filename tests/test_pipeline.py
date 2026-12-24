"""End-to-end on fictional data: build a demo wa.db, export per category, check what lands where.
Run: python3 -m pytest tests -q
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "digest"))
from export import export  # noqa: E402
from fake_data import build  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_export_on_fake_data(tmp_path):
    db = tmp_path / "wa.db"
    assert build(str(db)) > 100
    counts, unmapped = export(str(db), os.path.join(ROOT, "demo", "categories.json"), str(tmp_path / "out"), hours=48)
    assert set(counts) == {"family", "home", "interests", "work"}
    family = (tmp_path / "out" / "family.txt").read_text(encoding="utf-8")
    assert "מגש פירות" in family          # the Friday fruit platter is in the family export
    assert "דנה 💛" in family              # private chats can belong to a category too
    work = (tmp_path / "out" / "work.txt").read_text(encoding="utf-8")
    assert "pr/482" in work
    assert [j for j, _ in unmapped] == ["120363000000000999@g.us"]  # the new, unmapped group is reported
    assert "ping" not in (tmp_path / "out" / "interests.txt").read_text(encoding="utf-8")  # skipped bot group
