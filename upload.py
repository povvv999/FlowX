#!/usr/bin/env python3
"""upload.py - upload one finished episode to one channel.

    .venv/bin/python upload.py episodes/<channel>/002-...              # to that episode's own channel
    .venv/bin/python upload.py episodes/<channel>/002-... --public
    .venv/bin/python upload.py episodes/<channel>/002-... --at 2026-12-08T18:00:00+05:30   # scheduled

Exit code 3 means YouTube's daily upload quota is used up: try again after midnight Pacific time.

Writes upload.json in the episode folder with the video id, and refuses to upload the same episode
to the same channel twice.

Note: until Google audits your API project, YouTube locks API uploads to PRIVATE no matter what you
ask for. Make them public in YouTube Studio, or apply for the audit (see README.md).
"""
import json, os, re, sys

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

import channels
from yt_auth import can_comment, can_edit, creds

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(1)
    ep = os.path.abspath(a[0])
    account = a[1] if len(a) > 1 and not a[1].startswith("--") else channels.channel_of(ep)
    cfg = json.load(open(os.path.join(ROOT, "config.json")))
    s = json.load(open(os.path.join(ep, "script.json")))
    video = os.path.join(ep, "video.mp4")
    if not os.path.exists(video):
        sys.exit("no video.mp4 yet - run make_video.py first")
    log_p = os.path.join(ep, "upload.json")
    log = json.load(open(log_p)) if os.path.exists(log_p) else {}
    if account in log:
        sys.exit(f"already uploaded to '{account}': https://youtube.com/shorts/{log[account]['id']}")

    tags = [t.lstrip("#").strip() for t in s.get("tags", []) if t.strip("# ")]
    desc = s.get("description", "")
    tags_in_desc = set(re.findall(r"#(\w+)", desc.lower()))
    hashtags = [f"#{t.replace(' ', '')}" for t in tags if t.replace(" ", "").lower() not in tags_in_desc][:4]
    long = bool(s.get("long"))
    if long:
        hashtags = [h for h in hashtags if h.lower() != "#shorts"]
        desc = desc.rstrip() + chapters(ep, s)
    elif "#shorts" not in desc.lower() and "shorts" not in [t.lower() for t in tags]:
        hashtags.insert(0, "#shorts")
    if hashtags:
        desc = desc.rstrip() + "\n\n" + " ".join(hashtags)

    privacy = "public" if "--public" in a else cfg.get("privacy_on_upload", "private")
    # YouTube's "altered or synthetic content" label is for realistic footage a viewer could mistake for
    # real people, places or events. Clearly animated styles don't need it; the AI-picture slideshow can
    # look real, so it keeps the label.
    realistic_ai = s.get("style") == "photo"
    try:
        kids = bool(channels.get(account).get("kids"))  # channels made for young children must say so (COPPA)
    except KeyError:
        kids = False
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": kids, "containsSyntheticMedia": realistic_ai}
    if "--at" in a:
        status["privacyStatus"] = "private"  # YouTube requires private + publishAt for scheduling
        status["publishAt"] = a[a.index("--at") + 1]

    body = {"snippet": {"title": s["title"][:100], "description": desc[:5000], "tags": tags[:15],
                        "categoryId": "27",  # 27 = Education
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": status}
    # YouTube's translation feature: viewers whose YouTube is in Hindi, Telugu, ... see the title and
    # description in their language. Saying the audio is English lets YouTube auto-translate captions too.
    parts = "snippet,status"
    try:
        import translate
        loc = translate.for_upload(ep, s, desc[len((s.get("description") or "").rstrip()):])
    except Exception as e:
        loc = {}
        print(f"  translations skipped: {str(e)[:120]}", flush=True)
    if loc:
        body["localizations"] = loc
        parts += ",localizations"
        print(f"  translated title + description into {len(loc)} languages", flush=True)
    yt = build("youtube", "v3", credentials=creds(account))
    req = yt.videos().insert(part=parts, body=body,
                             media_body=MediaFileUpload(video, mimetype="video/mp4", resumable=True, chunksize=8 << 20))
    resp = None
    try:
        while resp is None:
            st, resp = req.next_chunk()
            if st:
                print(f"  {int(st.progress() * 100)}%", flush=True)
    except HttpError as e:
        if "quota" in str(e).lower() or "uploadLimitExceeded" in str(e):
            if "uploadLimitExceeded" in str(e):
                print(f"  LIMIT: '{account}' has uploaded as many videos as YouTube allows for now - this video waits", flush=True)
                _mark_limit(account, True)
            else:
                print("  QUOTA: the app's daily YouTube upload allowance is used up - this video waits for tomorrow", flush=True)
                _mark_limit(None, True)
            sys.exit(3)
        raise
    log[account] = {"id": resp["id"], "privacy": resp["status"]["privacyStatus"],
                    "publishAt": status.get("publishAt")}
    json.dump(log, open(log_p, "w"), indent=1)
    _mark_limit(account, False)
    url = f"https://youtube.com/{'watch?v=' if long else 'shorts/'}{resp['id']}"
    print(f"  uploaded to '{account}' as {resp['status']['privacyStatus']}: {url}", flush=True)
    after_upload(yt, account, resp["id"], ep, s, long)


def chapters(ep, s):
    """YouTube chapters for a long video, from each scene's chapter name and its start time."""
    try:
        times = json.load(open(os.path.join(ep, "timing.json")))["scenes"]
    except (OSError, ValueError, KeyError):
        return ""
    marks = []
    for sc, (a, _b) in zip(s["scenes"], times):
        name = (sc.get("chapter") or "").strip()
        if name and (not marks or marks[-1][1] != name):
            marks.append((0 if not marks else a, name))
    # YouTube shows chapters only with 3+ of them, starting at 0:00, each at least 10 seconds long
    marks = [m for i, m in enumerate(marks) if i == 0 or m[0] - marks[i - 1][0] >= 10]
    if len(marks) < 3:
        return ""
    return "\n\n" + "\n".join(f"{int(t) // 60}:{int(t) % 60:02d} {n}" for t, n in marks)


def after_upload(yt, account, vid, ep, s, long):
    """Extras that help a video get found and watched. Each one is skipped quietly if it can't be done."""
    thumb = os.path.join(ep, "yt_thumb.jpg")
    if long and os.path.exists(thumb):
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb, mimetype="image/jpeg")).execute()
            print("  thumbnail set", flush=True)
        except HttpError as e:
            print(f"  thumbnail not set (YouTube needs the channel phone-verified for custom thumbnails): {str(e)[:120]}", flush=True)
    if can_edit(account):
        try:
            pl = playlist(yt, account, long)
            yt.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": pl,
                                      "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            print("  added to the channel's playlist", flush=True)
        except Exception as e:
            print(f"  playlist skipped: {str(e)[:120]}", flush=True)
    q = (s.get("comment") or "").strip()
    try:
        kids = bool(channels.get(account).get("kids"))
    except KeyError:
        kids = False
    if q and can_comment(account) and not kids:  # comments are off on Made for Kids videos
        try:
            yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": vid,
                                       "topLevelComment": {"snippet": {"textOriginal": q}}}}).execute()
            print(f"  first comment posted: {q}", flush=True)
        except Exception as e:
            print(f"  comment skipped: {str(e)[:120]}", flush=True)


def playlist(yt, account, long):
    """The channel's FlowX playlist (one for Shorts, one for full videos), made the first time it's needed."""
    p = os.path.join(ROOT, "accounts", account, "playlists.json")
    try:
        known = json.load(open(p))
    except (OSError, ValueError):
        known = {}
    key = "long" if long else "shorts"
    if known.get(key):
        return known[key]
    ch = channels.get(account)
    niche = (ch.get("niche") or ch.get("name") or "Videos").strip()
    title = (niche[:1].upper() + niche[1:])[:60] + (" (full videos)" if long else "")
    r = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": title, "description": f"Every {'full video' if long else 'Short'} on {ch.get('name', 'this channel')}, newest last."},
        "status": {"privacyStatus": "public"}}).execute()
    known[key] = r["id"]
    json.dump(known, open(p, "w"), indent=1)
    return r["id"]


def _mark_limit(account, hit):
    """Remember which upload limit YouTube hit, so the night and the dashboard can show it.
    quota.json: {"project": <when the app's daily allowance ran out>, "channels": {id: <when that channel hit its limit>}}"""
    import datetime as dt
    p = os.path.join(ROOT, "quota.json")
    try:
        q = json.load(open(p)) if os.path.exists(p) else {}
    except ValueError:
        q = {}
    q.setdefault("channels", {})
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    if hit and account:
        q["channels"][account] = now
    elif hit:
        q["project"] = now
    else:
        q["channels"].pop(account, None)
        q.pop("project", None)
    try:
        json.dump(q, open(p, "w"), indent=1)
    except OSError:
        pass


if __name__ == "__main__":
    main()
