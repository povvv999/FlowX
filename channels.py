"""channels.py - the channel list (channels.json) and where each channel's episodes live.

A channel's id is also the name of its YouTube login (accounts/<id>/token.json) and its episode
folder (episodes/<id>/NNN-slug). Each channel has its own niche so no two channels post the same
kind of video.
"""
import json, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(ROOT, "channels.json")
SECRETS = os.path.join(ROOT, "secrets.json")


def load():
    return json.load(open(PATH)) if os.path.exists(PATH) else []


def save(chs):
    json.dump(chs, open(PATH, "w"), indent=1)


def get(cid):
    for c in load():
        if c["id"] == cid:
            return c
    raise KeyError(f"no channel '{cid}' in channels.json")


def make_id(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "channel"
    taken = {c["id"] for c in load()}
    cid, n = base, 2
    while cid in taken:
        cid, n = f"{base}-{n}", n + 1
    return cid


def episode_dir(cid):
    d = os.path.join(ROOT, "episodes", cid)
    os.makedirs(d, exist_ok=True)
    return d


def long_dir(cid):
    """5-minute videos live apart from Shorts: videos/<cid>/<NNN-slug>."""
    d = os.path.join(ROOT, "videos", cid)
    os.makedirs(d, exist_ok=True)
    return d


def channel_of(folder):
    """episodes/<cid>/<NNN-slug> -> cid"""
    return os.path.basename(os.path.dirname(os.path.abspath(folder)))


def signed_in(cid):
    return os.path.exists(os.path.join(ROOT, "accounts", cid, "token.json"))


def secrets():
    return json.load(open(SECRETS)) if os.path.exists(SECRETS) else {}


def save_secrets(s):
    json.dump(s, open(SECRETS, "w"), indent=1)
    os.chmod(SECRETS, 0o600)
