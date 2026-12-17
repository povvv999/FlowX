"""Free up space: delete the big files of videos that went up to YouTube more than N days ago.

    .venv/bin/python cleanup.py            # uses settings.json "keep_days" (10)
    .venv/bin/python cleanup.py --dry-run  # only list what would go

Only this Mac's copy is deleted; the video stays on YouTube. Videos that were never uploaded are kept.
Each episode keeps script.json (so topics aren't repeated), upload.json (the YouTube link and earnings)
and thumb.jpg (the picture in the Videos tab); a "cleaned" note marks it so it is never re-made.
"""
import json, os, shutil, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
KEEP = {"script.json", "upload.json", "delivered.json", "instagram.json", "thumb.jpg", "yt_thumb.jpg", "cleaned.json"}


def is_cleaned(folder):
    return os.path.exists(os.path.join(folder, "cleaned.json"))


def clean(days=10, dry=False, root=None):
    cutoff = time.time() - days * 86400
    freed, done = 0, []
    for base, cid in [(os.path.join(root or ROOT, b), c) for b in ("episodes", "videos")
                      if os.path.isdir(os.path.join(root or ROOT, b)) for c in sorted(os.listdir(os.path.join(root or ROOT, b)))]:
        cdir = os.path.join(base, cid)
        if not os.path.isdir(cdir):
            continue
        for slug in sorted(os.listdir(cdir)):
            f = os.path.join(cdir, slug)
            up = os.path.join(f, "upload.json")
            for other in ("delivered.json", "instagram.json"):  # a client's video handed over or posted as a Reel
                if not os.path.exists(up):
                    up = os.path.join(f, other)
            if not os.path.exists(up) or is_cleaned(f) or os.path.getmtime(up) > cutoff:
                continue
            try:
                if not json.load(open(up)):
                    continue
            except ValueError:
                continue
            size = 0
            for name in os.listdir(f):
                if name in KEEP:
                    continue
                p = os.path.join(f, name)
                size += sum(os.path.getsize(os.path.join(d, x)) for d, _, xs in os.walk(p) for x in xs) if os.path.isdir(p) \
                    else os.path.getsize(p)
                if not dry:
                    shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            if not dry:
                json.dump({"cleaned_at": time.strftime("%Y-%m-%d %H:%M"), "days": days},
                          open(os.path.join(f, "cleaned.json"), "w"))
            freed += size
            done.append(f"{cid}/{slug}")
    return done, freed


def keep_days():
    try:
        return int(json.load(open(os.path.join(ROOT, "settings.json"))).get("keep_days", 10))
    except (OSError, ValueError):
        return 10


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    days = keep_days()
    if days <= 0:
        sys.exit("Cleanup is off (keep_days is 0).")
    done, freed = clean(days, dry)
    for d in done:
        print(("would clean " if dry else "cleaned ") + d)
    print(f"{len(done)} video(s), {freed / 1e6:.0f} MB {'would be ' if dry else ''}freed (uploaded over {days} days ago)")
