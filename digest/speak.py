"""Read the spoken part of a digest (the text after the '---' line) out loud into an audio file.

Any TTS works: set WA_DIGEST_TTS to a command with {text} and {out}. The default is macOS `say`.
Usage: python3 digest/speak.py <digest.md> <out.m4a>
"""
import os
import shlex
import subprocess
import sys

DEFAULT = "say -v Carmit -o {out} --file-format=m4af --data-format=aac {text}"


def speak(digest_file, out_file):
    text = open(digest_file, encoding="utf-8").read()
    spoken = text.split("\n---\n", 1)[1].strip() if "\n---\n" in text else text
    cmd = os.environ.get("WA_DIGEST_TTS")
    if not cmd:
        if sys.platform != "darwin":
            raise SystemExit("no TTS configured: set WA_DIGEST_TTS (see README, Settings), or run without --voice")
        cmd = DEFAULT
    args = [a.replace("{text}", spoken).replace("{out}", out_file) for a in shlex.split(cmd)]
    subprocess.run(args, check=True)
    return out_file


if __name__ == "__main__":
    print(speak(sys.argv[1], sys.argv[2]))
