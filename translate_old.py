#!/usr/bin/env python3
"""translate_old.py - add YouTube translations (translate.py) to videos that went up before them.

    .venv/bin/python translate_old.py              # every channel that allows edits
    .venv/bin/python translate_old.py my-channel 3      # one channel, at most 3 videos
    .venv/bin/python translate_old.py --max=15     # every channel, at most 15 videos each

Needs the channel connected with "Allow edits" (the edit permission). Each video is done once:
upload.json lists the languages in "translated"; new languages get added later. Each update uses about 51 of the app's daily YouTube units.
"""
import json, os, sys

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import channels, translate
from yt_auth import can_edit, creds

ROOT = os.path.dirname(os.path.abspath(__file__))


def todo(cid):
    out = []
    for base in ("episodes", "videos"):
        d = os.path.join(ROOT, base, cid)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            ep = os.path.join(d, name)
            p = os.path.join(ep, "upload.json")
            try:
                log = json.load(open(p))
            except (OSError, ValueError):
                continue
            have = log.get(cid, {}).get("translated")
            if cid in log and not (isinstance(have, list) and set(translate.LANGS) <= set(have)):
                out.append((ep, p, log))
    return out


def run(cid, limit=None):
    if not can_edit(cid):
        print(f"  {cid}: skipped - press 'Allow edits' for it on the Channels page first", flush=True)
        return 0
    eps = todo(cid)[:limit] if limit else todo(cid)
    if not eps:
        return 0
    yt = build("youtube", "v3", credentials=creds(cid))
    done = 0
    for ep, p, log in eps:
        vid = log[cid]["id"]
        s = json.load(open(os.path.join(ep, "script.json")))
        try:
            items = yt.videos().list(part="snippet,localizations", id=vid).execute().get("items", [])
            if not items:  # deleted on YouTube: nothing to translate
                log[cid]["translated"] = list(translate.LANGS)
                json.dump(log, open(p, "w"), indent=1)
                continue
            sn = items[0]["snippet"]
            ours = (s.get("description") or "").rstrip()
            desc = sn.get("description", "")
            tail = desc[len(ours):] if ours and desc.startswith(ours) else ""
            loc = translate.for_upload(ep, s, tail)
            if not loc:
                continue
            body = {"id": vid,
                    "snippet": {"title": sn["title"], "description": desc, "categoryId": sn.get("categoryId", "27"),
                                "tags": sn.get("tags", []), "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                    "localizations": {**(items[0].get("localizations") or {}), **loc}}
            body["localizations"].pop("en", None)
            yt.videos().update(part="snippet,localizations", body=body).execute()
        except HttpError as e:
            if "quota" in str(e).lower():
                print("  QUOTA: the app's daily YouTube allowance is used up - the rest wait for tomorrow", flush=True)
                return done
            print(f"  {os.path.basename(ep)}: not translated: {str(e)[:150]}", flush=True)
            continue
        log[cid]["translated"] = sorted(loc)
        json.dump(log, open(p, "w"), indent=1)
        done += 1
        print(f"  {cid}: translated '{s['title']}' ({len(loc)} languages)", flush=True)
    return done


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--max=")]
    mx = next((int(x[6:]) for x in sys.argv[1:] if x.startswith("--max=")), None)
    cids = [a[0]] if a else [c["id"] for c in channels.load()]
    limit = int(a[1]) if len(a) > 1 else mx
    total = sum(run(c, limit) for c in cids)
    print(f"  done: {total} old videos translated", flush=True)


if __name__ == "__main__":
    main()
