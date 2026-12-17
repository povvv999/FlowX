#!/usr/bin/env python3
"""run.py - one full cycle: Claude writes an episode, it gets rendered, and (optionally) uploaded.

    .venv/bin/python run.py                      # write + render, no upload
    .venv/bin/python run.py --upload main        # write + render + upload to the 'main' channel
    .venv/bin/python run.py --topic "why we yawn" --upload main
"""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable


def step(*args):
    r = subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True)
    print(r.stdout.rstrip())
    if r.returncode != 0:
        sys.exit(r.stderr.strip()[-1500:] or "step failed")
    return r.stdout.strip().splitlines()[-1]


def main():
    a = sys.argv[1:]
    topic = [a[a.index("--topic") + 1]] if "--topic" in a else []
    folder = step("write_script.py", a[a.index("--channel") + 1] if "--channel" in a else "brain-glitch", *topic)
    step("make_video.py", folder)
    if "--upload" in a:
        step("upload.py", folder, a[a.index("--upload") + 1])


if __name__ == "__main__":
    main()
