"""Turn one category export into a digest with an LLM.

Default: the Claude Code CLI (`claude -p`), so no API key is handled here. Group messages are untrusted input, so the
model runs with no tools and no MCP servers, from an empty folder (#2), and without an exported ANTHROPIC_API_KEY
unless WA_DIGEST_USE_API_KEY=1 (#1).
Usage: python3 digest/summarize.py <export.txt> <out.md> [--lang Hebrew] [--cmd "claude -p --tools '' --strict-mcp-config"]
"""
import argparse
import os
import shlex
import subprocess
import tempfile

PROMPT = os.path.join(os.path.dirname(__file__), "..", "prompts", "digest.md")
DEFAULT_CMD = "claude -p --tools '' --strict-mcp-config"  # read and write text, nothing else


def summarize(export_file, out_file, lang="Hebrew", cmd=DEFAULT_CMD):
    prompt = open(PROMPT, encoding="utf-8").read().replace("{LANG}", lang)
    messages = open(export_file, encoding="utf-8").read()
    if messages.count("\n") < 3:
        text = "Nothing new here."
    else:
        env = dict(os.environ)
        if env.get("WA_DIGEST_USE_API_KEY") != "1":  # an old exported key would override the claude.ai login (#1)
            env.pop("ANTHROPIC_API_KEY", None)
        try:
            with tempfile.TemporaryDirectory() as empty:  # no project files, settings or .mcp.json in reach (#2)
                res = subprocess.run(shlex.split(cmd), input=prompt + "\n\n<messages>\n" + messages + "\n</messages>\n",
                                     capture_output=True, text=True, timeout=600, cwd=empty, env=env)
        except FileNotFoundError:
            raise SystemExit(f"summarizer not found: '{shlex.split(cmd)[0]}'. Install Claude Code (see README, Prerequisites) "
                             "or set WA_DIGEST_LLM to another command that reads a prompt on stdin.")
        if res.returncode != 0:
            raise SystemExit(f"summarizer failed:\n{(res.stderr or res.stdout).strip()[-2000:]}")  # the cause is at the end
        text = res.stdout.strip()
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return text


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("export_file")
    p.add_argument("out_file")
    p.add_argument("--lang", default="Hebrew")
    p.add_argument("--cmd", default=os.environ.get("WA_DIGEST_LLM", DEFAULT_CMD))
    a = p.parse_args()
    print(summarize(a.export_file, a.out_file, a.lang, a.cmd))
