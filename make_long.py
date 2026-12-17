#!/usr/bin/env python3
"""make_long.py - write, animate and upload one ~5 minute landscape video for a channel.

    .venv/bin/python make_long.py <channel>                   # Claude picks the topic in the channel's niche
    .venv/bin/python make_long.py <channel> "why we dream"    # you pick the topic

The same pipeline as a Short (write_script.py --long, make_video.py, upload.py), with chapters, a thumbnail,
the channel's playlist and a first-comment question. If YouTube's upload limit is reached, the video
waits and goes up with the next run.
"""
import os, subprocess, sys

import channels
import night

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable


def run(*args):
    """Run one step, passing its output through. Returns (exit code, last line)."""
    p = subprocess.Popen([PY, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    last = ""
    for ln in p.stdout:
        ln = ln.rstrip()
        if ln:
            last = ln
            print(ln, flush=True)
    return p.wait(), last


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cid, topic = sys.argv[1], sys.argv[2:]
    channels.get(cid)  # fails early on an unknown channel
    print("writing the script ...", flush=True)
    code, folder = run("write_script.py", cid, "--long", *topic)
    if code != 0 or not os.path.isdir(folder):
        sys.exit("script failed: " + folder)
    print("making the video (a 5 minute video takes several minutes) ...", flush=True)
    code, last = run("make_video.py", folder)
    if code != 0:
        sys.exit("video failed: " + last)
    if not channels.signed_in(cid):
        print(f"made {folder}; not uploaded, because this channel isn't connected to YouTube")
        return
    public = ["--public"] if night.load_settings().get("public") else []
    code, last = run("upload.py", folder, *public)
    if code == 3:
        print("made; YouTube's upload limit is reached, so it uploads with the next run")
    elif code != 0:
        sys.exit("upload failed: " + last)
    else:
        print(last)


if __name__ == "__main__":
    main()
