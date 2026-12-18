"""Clip a YouTube video into vertical Shorts.

    .venv/bin/python clip.py <channel-id> <youtube-url> [--count 3]
    .venv/bin/python clip.py --remake episodes/<channel>/<folder>     # rebuild one clip's video.mp4

How it works: fetch only the video's transcript (no video yet), ask Claude to pick the best
self-contained 20-58 s moments, then download just those sections, frame them 9:16 over a blurred copy,
burn in word-by-word captions and a headline, and save each one as a normal episode (so the Videos tab,
Script dialog and the night run's uploads all see it). Only the short sections are downloaded and the
downloads are deleted afterwards. Prints each new episode folder; the last line is the last folder.

Use it on your own videos or ones you have permission to reuse.
"""
import glob, json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import channels  # noqa: E402

W, H = 1080, 1920
FONT = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
FONT2 = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
if not os.path.exists(FONT):  # Windows / Linux
    from make_video import find_font
    FONT, FONT2 = find_font(FONT), find_font(FONT2)
YELLOW = (255, 225, 77)

PICK_PROMPT = """You pick the best moments of a YouTube video to post as separate YouTube Shorts.

Video: {title}
Channel: {uploader}
The Shorts go to a channel about: {niche}

Transcript, each line starts with its time in seconds:
{transcript}

Pick up to {count} moments. Each one:
- 20 to 58 seconds long, and makes sense on its own to someone who never saw the video.
- Starts on a strong line (a surprising claim, a question, a punchline setup), never mid-sentence.
- Ends on a finished thought or payoff, never mid-sentence.
- Moments must not overlap. Best first.
Use the times from the transcript for "start" and "end".

Reply with ONLY this JSON, no code fences:
{{"clips": [{{"start": 12.3, "end": 51.0, "title": "under 60 characters, concrete",
  "hook": "2-5 WORD HEADLINE IN CAPS", "description": "Two plain sentences.", "tags": ["...", "..."]}}]}}"""


def say(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- yt-dlp

def ytdlp(args, cwd):
    env = dict(os.environ)
    try:
        from make_video import node_bin
        env["PATH"] = os.path.dirname(node_bin()) + os.pathsep + env.get("PATH", "")
    except Exception:
        pass
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "--no-playlist", "--js-runtimes", "node", "--no-progress", *args],
                       cwd=cwd, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        err = [l for l in (r.stderr or r.stdout).splitlines() if "ERROR" in l] or (r.stderr or r.stdout).splitlines()[-3:]
        raise SystemExit("YouTube download failed: " + " ".join(err)[-400:])
    return r


def words_of(json3):
    """[(start, end, word)] from a YouTube json3 caption file (word-timed auto captions or line captions)."""
    ev = [e for e in json.load(open(json3)).get("events", []) if e.get("segs")]
    out = []
    for e in ev:
        base, dur = e.get("tStartMs", 0) / 1000, e.get("dDurationMs", 0) / 1000
        segs = [s for s in e["segs"] if s.get("utf8", "").strip()]
        if not segs:
            continue
        if len(segs) > 1 or "tOffsetMs" in segs[0]:
            for k, s in enumerate(segs):
                t0 = base + s.get("tOffsetMs", 0) / 1000
                t1 = base + segs[k + 1].get("tOffsetMs", 0) / 1000 if k + 1 < len(segs) else base + dur
                for w in s["utf8"].split():
                    out.append([t0, max(t0 + .05, t1), w])
        else:
            ws = segs[0]["utf8"].replace("\n", " ").split()
            step = (dur or len(ws) * .3) / max(1, len(ws))
            for k, w in enumerate(ws):
                out.append([base + k * step, base + (k + 1) * step, w])
    out.sort(key=lambda x: x[0])
    clean = []
    for w in out:  # auto captions repeat lines; drop exact time+word duplicates and tidy overlaps
        if clean and abs(clean[-1][0] - w[0]) < .01 and clean[-1][2] == w[2]:
            continue
        if clean and clean[-1][1] > w[0]:
            clean[-1][1] = w[0]
        clean.append(w)
    return [tuple(w) for w in clean if not re.fullmatch(r"\[.*\]", w[2])]


def fetch_transcript(url, work):
    ytdlp(["--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", "en,en-US,en-GB,en-orig",
           "--sub-format", "json3", "--write-info-json", "-o", "src.%(ext)s", url], work)
    info = json.load(open(os.path.join(work, "src.info.json")))
    subs = sorted(glob.glob(os.path.join(work, "src.*.json3")), key=lambda p: (not p.endswith(".en.json3"), p))
    if not subs:
        raise SystemExit("This video has no English captions, so FlowX can't find the best moments in it.")
    return info, words_of(subs[0])


def transcript_text(words, limit=110000):
    lines, cur, t = [], [], None
    for a, b, w in words:
        if t is None:
            t = a
        cur.append(w)
        if len(cur) >= 14 or w[-1:] in ".?!":
            lines.append(f"[{t:.1f}] " + " ".join(cur))
            cur, t = [], None
    if cur:
        lines.append(f"[{t:.1f}] " + " ".join(cur))
    txt = "\n".join(lines)
    return txt[:limit]


def snap(words, start, end):
    """Move start/end onto word boundaries so a clip never opens or closes mid-word."""
    inside = [w for w in words if w[0] >= start - .4 and w[1] <= end + .8]
    if not inside:
        return start, end, []
    return max(0, inside[0][0] - .15), inside[-1][1] + .35, inside


def download_section(url, a, b, work, name):
    ytdlp(["-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/b",
           "--download-sections", f"*{a:.2f}-{b:.2f}", "--force-keyframes-at-cuts",
           "--merge-output-format", "mp4", "-o", name + ".%(ext)s", url], work)
    got = glob.glob(os.path.join(work, name + ".*"))
    if not got:
        raise SystemExit("YouTube download failed: no file")
    return got[0]


# ---------------------------------------------------------------- frame + captions

def probe_size(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    w, h = (int(x) for x in r.stdout.strip().split(",")[:2])
    return w, h


def layout(sw, sh):
    """Where the sharp video sits in the 1080x1920 frame, and where text goes."""
    landscape = sw > sh
    scale = min(W / sw, 1500 / sh) * (1.25 if landscape else 1)
    fw, fh = int(sw * scale) // 2 * 2, int(sh * scale) // 2 * 2
    fy = (H - fh) // 2 - 60
    head_y = max(150, fy - 190) if landscape else 190
    cap_y = fy + fh + 120 if landscape else H - 470
    return fw, fh, fy, head_y, cap_y, min(fw, W)


def chunks_of(words, size=3, gap=.6):
    out, cur = [], []
    for w in words:
        if cur and (len(cur) >= size or w[0] - cur[-1][1] > gap or cur[-1][2][-1:] in ".?!,"):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def draw_layer(path, hook, credit, chunk, active, head_y, cap_y):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if hook:  # headline in a white rounded box
        f = ImageFont.truetype(FONT, 62)
        tw = d.textlength(hook, font=f)
        while tw > W - 160 and f.size > 36:
            f = ImageFont.truetype(FONT, f.size - 4)
            tw = d.textlength(hook, font=f)
        x0 = (W - tw) / 2
        d.rounded_rectangle([x0 - 34, head_y - 22, x0 + tw + 34, head_y + f.size + 30], radius=28, fill=(255, 255, 255, 245))
        d.text((x0, head_y), hook, font=f, fill=(24, 26, 40))
    if chunk:
        f = ImageFont.truetype(FONT, 84)
        txt = [w[2].upper() for w in chunk]
        widths = [d.textlength(t, font=f) for t in txt]
        space = d.textlength(" ", font=f)
        total = sum(widths) + space * (len(txt) - 1)
        while total > W - 120 and f.size > 44:
            f = ImageFont.truetype(FONT, f.size - 6)
            widths = [d.textlength(t, font=f) for t in txt]
            space = d.textlength(" ", font=f)
            total = sum(widths) + space * (len(txt) - 1)
        x = (W - total) / 2
        for k, (t, tw) in enumerate(zip(txt, widths)):
            if k == active:
                d.rounded_rectangle([x - 14, cap_y - 10, x + tw + 14, cap_y + f.size + 22], radius=18, fill=YELLOW + (255,))
                d.text((x, cap_y), t, font=f, fill=(24, 26, 40))
            else:
                d.text((x, cap_y), t, font=f, fill=(255, 255, 255), stroke_width=9, stroke_fill=(20, 22, 34))
            x += tw + space
    if credit:
        f = ImageFont.truetype(FONT2, 30)
        tw = d.textlength(credit, font=f)
        d.text(((W - tw) / 2, H - 150), credit, font=f, fill=(255, 255, 255, 200), stroke_width=3, stroke_fill=(0, 0, 0, 160))
    im.save(path)


def render_clip(src, words, a, dur, hook, credit, out, work):
    sw, sh = probe_size(src)
    fw, fh, fy, head_y, cap_y, cw = layout(sw, sh)
    layers = os.path.join(work, "layers")
    shutil.rmtree(layers, ignore_errors=True)
    os.makedirs(layers)
    rel = [(max(0, s - a), max(0, e - a), w) for s, e, w in words if e - a > 0 and s - a < dur]
    # a timeline of caption states: (start, png)
    blank = os.path.join(layers, "blank.png")
    draw_layer(blank, hook, credit, None, -1, head_y, cap_y)
    timeline, n = [(0.0, blank)], 0
    for ch in chunks_of(rel):
        for k, w in enumerate(ch):
            n += 1
            p = os.path.join(layers, f"{n:04d}.png")
            draw_layer(p, hook, credit, ch, k, head_y, cap_y)
            timeline.append((w[0], p))
        timeline.append((ch[-1][1] + .25, blank))
    timeline.sort(key=lambda x: x[0])
    lst = os.path.join(work, "layers.txt")
    with open(lst, "w") as f:
        f.write("ffconcat version 1.0\n")
        for k, (t, p) in enumerate(timeline):
            nxt = timeline[k + 1][0] if k + 1 < len(timeline) else dur
            d = max(.04, min(dur, nxt) - t)
            if t >= dur:
                break
            f.write(f"file '{p}'\nduration {d:.3f}\n")
        f.write(f"file '{timeline[-1][1]}'\n")
    fc = (f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=38,"
          f"eq=brightness=-0.18:saturation=1.1[bg];[b]scale={fw}:{fh},crop={cw}:{fh}[fg];"
          f"[bg][fg]overlay=(W-w)/2:{fy}[v1];[1:v]format=rgba[cap];[v1][cap]overlay=0:0:format=auto,format=yuv420p[v]")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-f", "concat", "-safe", "0", "-i", lst,
                        "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-t", f"{dur:.2f}", "-r", "30",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-movflags", "+faststart", out],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("ffmpeg failed: " + r.stderr[-400:])
    shutil.rmtree(layers, ignore_errors=True)


def thumb(video, ep):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.5", "-i", video, "-frames:v", "1",
                    "-vf", "scale=540:-2", "-q:v", "3", os.path.join(ep, "thumb.jpg")], capture_output=True)


def build(ep):
    """Download this episode's section and render video.mp4 + thumb.jpg."""
    s = json.load(open(os.path.join(ep, "script.json")))
    c = s["clip"]
    work = tempfile.mkdtemp(prefix="flowx-clip-")
    try:
        src = download_section(c["url"], c["start"], c["end"], work, "part")
        words = [tuple(w) for w in c.get("words", [])]
        hook = (s["scenes"][0].get("show") if s.get("scenes") else "") or ""
        credit = f"Source: {c['uploader']}" if c.get("uploader") else ""
        out = os.path.join(ep, "video.mp4")
        render_clip(src, words, c["start"], c["end"] - c["start"], hook, credit, out, work)
        thumb(out, ep)
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def make_clips(cid, url, count):
    from write_script import ask_claude, save_episode
    ch = channels.get(cid)
    work = tempfile.mkdtemp(prefix="flowx-clip-")
    try:
        say("reading the video's captions ...")
        info, words = fetch_transcript(url, work)
        if len(words) < 40:
            raise SystemExit("The captions are too short to clip.")
        title, uploader = info.get("title", ""), info.get("uploader") or info.get("channel") or ""
        page = info.get("webpage_url") or url
        say(f"  {title} ({len(words)} words)")
        say("picking the best moments ...")
        r = ask_claude(PICK_PROMPT.format(title=title, uploader=uploader, niche=ch.get("niche", ""),
                                          transcript=transcript_text(words), count=count))
        picks, used = [], []
        for p in r.get("clips", []):
            try:
                a, b, inside = snap(words, float(p["start"]), float(p["end"]))
            except (KeyError, TypeError, ValueError):
                continue
            if not inside or b - a < 12 or b - a > 62 or any(a < ub and b > ua for ua, ub in used):
                continue
            used.append((a, b))
            picks.append((a, b, inside, p))
            if len(picks) >= count:
                break
        if not picks:
            raise SystemExit("Claude found no clip-able moments in this video.")
        last = None
        for k, (a, b, inside, p) in enumerate(picks, 1):
            say(f"clip {k}/{len(picks)}: {p.get('title', '')} ({b - a:.0f}s)")
            desc = (p.get("description") or "").strip()
            desc += f"\n\nClip from \"{title}\" by {uploader}: {page}\n#shorts"
            hook = re.sub(r"\s+", " ", str(p.get("hook") or "")).strip().upper()[:40]
            script = {"slug": re.sub(r"[^a-z0-9]+", "-", (p.get("title") or "clip").lower()).strip("-")[:40] or "clip",
                      "title": (p.get("title") or title)[:95], "description": desc[:4800],
                      "tags": [t for t in (p.get("tags") or []) if isinstance(t, str)][:10],
                      "scenes": [{"say": " ".join(w[2] for w in inside), "show": hook}], "own": True,
                      "clip": {"url": page, "start": round(a, 2), "end": round(b, 2), "source_title": title,
                               "uploader": uploader, "words": [[round(w[0], 2), round(w[1], 2), w[2]] for w in inside]}}
            ep = save_episode(ch, script)
            build(ep)
            last = ep
            say(ep)
        return last
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--remake":
        ep = os.path.abspath(sys.argv[2])
        say(build(ep))
        return
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    cid, url = sys.argv[1], sys.argv[2]
    count = 3
    if "--count" in sys.argv:
        count = max(1, min(8, int(sys.argv[sys.argv.index("--count") + 1])))
    if not re.match(r"https?://(www\.|m\.)?(youtube\.com|youtu\.be)/", url):
        sys.exit("That doesn't look like a YouTube link.")
    make_clips(cid, url, count)


if __name__ == "__main__":
    main()
