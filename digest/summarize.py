"""Turn one category export into a digest with an LLM.

Default: the Claude Code CLI (`claude -p`), so no API key is handled here.
Usage: python3 digest/summarize.py <export.txt> <out.md> [--lang Hebrew] [--cmd "claude -p"]
"""
import argparse
import os
import shlex
import subprocess

PROMPT = os.path.join(os.path.dirname(__file__), "..", "prompts", "digest.md")


def summarize(export_file, out_file, lang="Hebrew", cmd="claude -p"):
    prompt = open(PROMPT, encoding="utf-8").read().replace("{LANG}", lang)
    messages = open(export_file, encoding="utf-8").read()
    if messages.count("\n") < 3:
        text = "Nothing new here."
    else:
        try:
            res = subprocess.run(shlex.split(cmd), input=prompt + "\n\n<messages>\n" + messages + "\n</messages>\n",
                                 capture_output=True, text=True, timeout=600)
        except FileNotFoundError:
            raise SystemExit(f"summarizer not found: '{shlex.split(cmd)[0]}'. Install Claude Code (see README, Prerequisites) "
                             "or set WA_DIGEST_LLM to another command that reads a prompt on stdin.")
        if res.returncode != 0:
            raise SystemExit(f"summarizer failed: {res.stderr.strip()[:500]}")
        text = res.stdout.strip()
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return text


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("export_file")
    p.add_argument("out_file")
    p.add_argument("--lang", default="Hebrew")
    p.add_argument("--cmd", default=os.environ.get("WA_DIGEST_LLM", "claude -p"))
    a = p.parse_args()
    print(summarize(a.export_file, a.out_file, a.lang, a.cmd))
