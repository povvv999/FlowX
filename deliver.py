#!/usr/bin/env python3
"""deliver.py - hands a finished video to a client who posts it themselves ("files" delivery).

    .venv/bin/python deliver.py episodes/<channel>/<NNN-slug>

Puts video.mp4, the thumbnail and caption.txt (title, description, hashtags, first comment) in
<deliveries_dir>/<client>/<YYYY-MM>/<NNN-slug>/ and writes delivered.json in the episode folder so it
is never delivered twice. deliveries_dir is ~/FlowX/deliveries unless settings.json says otherwise: point it
at a Google Drive folder shared with your clients and each video reaches them on its own.
The video is hard-linked where possible, so it takes no extra disk space.
"""
import datetime as dt, json, os, shutil, sys

import channels
import clients

ROOT = os.path.dirname(os.path.abspath(__file__))


def deliveries_dir():
    import night
    d = night.load_settings().get("deliveries_dir") or os.path.join(ROOT, "deliveries")
    return os.path.expanduser(d)


def caption(s):
    tags = " ".join(t if t.startswith("#") else "#" + t.replace(" ", "") for t in s.get("tags", []))
    out = [s.get("title", ""), "", (s.get("description") or "").strip(), "", tags]
    if s.get("comment"):
        out += ["", "Pin this as the first comment:", s["comment"]]
    return "\n".join(out).strip() + "\n"


def _put(src, dst):
    if os.path.exists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)
    except OSError:          # another disk (e.g. Google Drive's folder): copy instead
        shutil.copy2(src, dst)


def deliver(folder):
    folder = os.path.abspath(folder)
    cid = channels.channel_of(folder)
    c = clients.client_of(cid)
    if c is None:
        raise SystemExit(f"channel '{cid}' belongs to no client")
    video = os.path.join(folder, "video.mp4")
    if not os.path.exists(video):
        raise SystemExit("no video.mp4 yet")
    s = json.load(open(os.path.join(folder, "script.json")))
    out = os.path.join(deliveries_dir(), c["id"], dt.date.today().strftime("%Y-%m"), os.path.basename(folder))
    os.makedirs(out, exist_ok=True)
    _put(video, os.path.join(out, "video.mp4"))
    for t in ("thumb.jpg", "yt_thumb.jpg"):
        if os.path.exists(os.path.join(folder, t)):
            _put(os.path.join(folder, t), os.path.join(out, t))
    open(os.path.join(out, "caption.txt"), "w").write(caption(s))
    json.dump({"client": c["id"], "path": out, "at": dt.datetime.now().isoformat(timespec="seconds")},
              open(os.path.join(folder, "delivered.json"), "w"), indent=1)
    print(f"delivered to {c['name']}: {out}")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    deliver(sys.argv[1])
