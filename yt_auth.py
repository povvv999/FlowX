#!/usr/bin/env python3
"""yt_auth.py - sign one YouTube channel in, once. Tokens stay on this computer.

    .venv/bin/python yt_auth.py main            # opens your browser; pick the channel's Google account

Needs client_secret.json in this folder (a free "Desktop app" OAuth client from Google Cloud -
see README.md). Saves accounts/<name>/token.json. Every other script reuses it.
"""
import os, sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = os.path.dirname(os.path.abspath(__file__))
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube",           # edit your own videos (e.g. remove the AI label)
    "https://www.googleapis.com/auth/youtube.force-ssl", # post the first comment under each video
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/yt-analytics-monetary.readonly",
]


def accounts():
    d = os.path.join(ROOT, "accounts")
    return sorted(a for a in os.listdir(d) if os.path.exists(os.path.join(d, a, "token.json"))) if os.path.isdir(d) else []


def creds(account):
    """Load (and refresh) the saved token for one channel."""
    p = os.path.join(ROOT, "accounts", account, "token.json")
    if not os.path.exists(p):
        sys.exit(f"no login for '{account}' yet - run: .venv/bin/python yt_auth.py {account}")
    # keep the scopes this login was actually granted: asking for more on refresh would fail
    c = Credentials.from_authorized_user_file(p)
    if not c.valid and c.refresh_token:
        c.refresh(Request())
        open(p, "w").write(c.to_json())
    return c


EDIT_SCOPE = "https://www.googleapis.com/auth/youtube"


def can_edit(account):
    """True once this channel was connected with permission to edit its videos."""
    import json
    p = os.path.join(ROOT, "accounts", account, "token.json")
    try:
        return EDIT_SCOPE in (json.load(open(p)).get("scopes") or [])
    except (OSError, ValueError):
        return False


COMMENT_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"


def can_comment(account):
    import json
    p = os.path.join(ROOT, "accounts", account, "token.json")
    try:
        return COMMENT_SCOPE in (json.load(open(p)).get("scopes") or [])
    except (OSError, ValueError):
        return False


def login(account):
    secret = os.path.join(ROOT, "client_secret.json")
    if not os.path.exists(secret):
        sys.exit("client_secret.json is missing - see 'One-time Google setup' in README.md")
    flow = InstalledAppFlow.from_client_secrets_file(secret, SCOPES)
    c = flow.run_local_server(port=0, prompt="select_account consent", access_type="offline")
    d = os.path.join(ROOT, "accounts", account)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "token.json")
    open(p, "w").write(c.to_json())
    os.chmod(p, 0o600)
    info = sync_channel_info(account, c)
    print(f"  signed in '{account}' -> {info.get('title', '(no channel on this account yet)')}")


def sync_channel_info(account, c=None):
    """Save which real YouTube channel this login is, and copy its name + handle into channels.json."""
    import json
    from googleapiclient.discovery import build
    import channels
    c = c or creds(account)
    r = build("youtube", "v3", credentials=c).channels().list(part="snippet", mine=True).execute()
    if not r.get("items"):
        return {}
    sn = r["items"][0]["snippet"]
    info = {"id": r["items"][0]["id"], "title": sn["title"], "handle": sn.get("customUrl", "")}
    json.dump(info, open(os.path.join(ROOT, "accounts", account, "channel.json"), "w"), indent=1)
    chs = channels.load()
    for ch in chs:
        if ch["id"] == account:
            ch["name"] = info["title"]
            if info["handle"]:
                ch["handle"] = info["handle"] if info["handle"].startswith("@") else "@" + info["handle"]
    channels.save(chs)
    return info


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    login(sys.argv[1])
