#!/usr/bin/env python3
"""fix_labels.py - take YouTube's "altered or synthetic content" (AI) label off a channel's animated videos.

    .venv/bin/python fix_labels.py <channel>          # change them
    .venv/bin/python fix_labels.py <channel> --dry    # only list what would change

Only touches videos FlowX uploaded (it reads each episode's upload.json), and only animated ones:
videos in the Picture slideshow style keep the label, because those AI pictures can look real.
Needs the channel connected with edit permission (press Connect again on the Channels page).
"""
import json, os, sys

from googleapiclient.discovery import build

import channels
from yt_auth import can_edit, creds

ROOT = os.path.dirname(os.path.abspath(__file__))


def flowx_videos(cid):
    """{video id: style} for every video FlowX uploaded to this channel."""
    out = {}
    folders = [os.path.join(d, x) for d in (channels.episode_dir(cid), channels.long_dir(cid))
               for x in sorted(os.listdir(d))]
    for f in folders:
        try:
            up = json.load(open(os.path.join(f, "upload.json")))
            vid = up[cid]["id"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        try:
            style = json.load(open(os.path.join(f, "script.json"))).get("style", "")
        except (OSError, ValueError):
            style = ""
        out[vid] = style
    return out


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(1)
    cid, dry = a[0], "--dry" in a
    if not can_edit(cid):
        sys.exit(f"'{cid}' needs to be connected again to allow edits: press Connect on the Channels page")
    vids = {v: st for v, st in flowx_videos(cid).items() if st != "photo"}
    yt = build("youtube", "v3", credentials=creds(cid))
    ids, changed, kept = list(vids), 0, 0
    for i in range(0, len(ids), 50):
        for item in yt.videos().list(part="status", id=",".join(ids[i:i + 50])).execute().get("items", []):
            st = item["status"]
            if not st.get("containsSyntheticMedia"):
                kept += 1
                continue
            if dry:
                print(f"  would remove the AI label: https://youtube.com/shorts/{item['id']}")
                changed += 1
                continue
            # an update replaces the whole status, so send back what YouTube has, with only the label changed
            body = {k: st[k] for k in ("privacyStatus", "embeddable", "license", "publicStatsViewable",
                                       "selfDeclaredMadeForKids", "publishAt") if k in st}
            body["containsSyntheticMedia"] = False
            yt.videos().update(part="status", body={"id": item["id"], "status": body}).execute()
            changed += 1
            print(f"  removed the AI label: https://youtube.com/shorts/{item['id']}", flush=True)
    verb = "would remove" if dry else "removed"
    print(f"{cid}: {verb} the AI label on {changed} video(s); {kept} already had none")


if __name__ == "__main__":
    main()
