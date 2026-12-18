#!/usr/bin/env python3
"""make_video.py - turn one episode script into a finished 1080x1920 YouTube Short.

    .venv/bin/python make_video.py episodes/001-invisible-nose

Reads   episodes/<slug>/script.json   (title, description, tags, scenes[{say, show}])
Writes  episodes/<slug>/video.mp4     plus voice.wav and timing.json alongside it

Everything is free and local: Piper for the voice, Pillow for the frames, ffmpeg for the encode.
Drop royalty-free tracks (YouTube Audio Library is free) into music/ and one is mixed in quietly;
with no music it uses a soft generated pad.
"""
import json, os, random, re, subprocess, sys, wave

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
BG_PAD = 140  # background is drawn larger than the frame so it can drift slowly


def cfg():
    return json.load(open(os.path.join(ROOT, "config.json")))


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---------------------------------------------------------------- voice

def tts(text, out_wav, c):
    subprocess.run(
        [sys.executable, "-m", "piper", "-m", os.path.join(ROOT, c["voice_model"]), "-f", out_wav,
         "--length-scale", str(c["voice_speed"])],
        input=text.encode(), check=True, capture_output=True)


def build_voice(scenes, work, c):
    """One wav per scene, joined with a short gap. Returns scene start/end times."""
    parts, times, t = [], [], 0.0
    params = None
    for i, s in enumerate(scenes):
        p = os.path.join(work, f"scene{i}.wav")
        tts(s["say"], p, c)
        with wave.open(p) as w:
            params = params or w.getparams()
            frames = w.readframes(w.getnframes())
            dur = w.getnframes() / w.getframerate()
        gap = int(params.framerate * c["gap_between_scenes"]) * params.sampwidth * params.nchannels
        parts.append(frames + b"\x00" * gap)
        times.append((t, t + dur))
        t += dur + c["gap_between_scenes"]
    out = os.path.join(work, "voice.wav")
    with wave.open(out, "wb") as w:
        w.setparams(params)
        for f in parts:
            w.writeframes(f)
    for i in range(len(scenes)):
        os.remove(os.path.join(work, f"scene{i}.wav"))
    return out, times, t


def word_times(text, start, end):
    """Spread a scene's words across its speech time, weighted by length, with a pause after punctuation."""
    words = text.split()
    weights = [len(re.sub(r"\W", "", w)) + 2 + (3 if re.search(r"[.,!?;:]$", w) else 0) for w in words]
    total = sum(weights) or 1
    out, t = [], start
    for w, k in zip(words, weights):
        d = (end - start) * k / total
        out.append((w, t, t + d))
        t += d
    return out


def chunk_words(wt, max_words=3, max_chars=16):
    """Group words into on-screen caption chunks, breaking at punctuation or when a chunk gets long."""
    chunks, cur = [], []
    for item in wt:
        if cur and len(" ".join(w for w, _, _ in cur + [item])) > max_chars:
            chunks.append(cur)
            cur = []
        cur.append(item)
        if len(cur) >= max_words or re.search(r"[.,!?;:]$", item[0]):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


# ---------------------------------------------------------------- visuals

FONT_FALLBACKS = {  # the same look on Windows and Linux when the Mac font path isn't there
    "black": ["C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "bold": ["C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}


def find_font(path):
    if os.path.exists(path):
        return path
    kind = "black" if "black" in os.path.basename(path).lower() else "bold"
    for p in FONT_FALLBACKS[kind] + FONT_FALLBACKS["bold"]:
        if os.path.exists(p):
            return p
    return path


_fonts = {}


def font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(find_font(path), size)
    return _fonts[k]


def background(palette, seed):
    rnd = random.Random(seed)
    bw, bh = W + BG_PAD * 2, H + BG_PAD * 2
    c1, c2 = hex_rgb(palette[0]), hex_rgb(palette[1])
    grad = Image.new("RGB", (1, bh))
    for y in range(bh):
        k = y / (bh - 1)
        grad.putpixel((0, y), tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3)))
    img = grad.resize((bw, bh))
    glow = Image.new("RGB", (bw, bh), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    for _ in range(6):
        r = rnd.randint(180, 420)
        x, y = rnd.randint(0, bw), rnd.randint(0, bh)
        col = tuple(min(255, v + 70) for v in c2)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.blend(img, glow, 0.35)
    # vignette so white text always holds contrast
    vig = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(vig).ellipse([-bw * 0.3, -bh * 0.15, bw * 1.3, bh * 1.15], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(200))
    return Image.composite(img, Image.new("RGB", (bw, bh), (0, 0, 0)), vig)


ZOOM = 1.10  # how far each photo pushes in (or out) across its scene
FADE = 0.22  # crossfade between scenes, seconds


def photo_background(path):
    """Scene image scaled to cover the frame with room to zoom, darkened where the text sits."""
    src = Image.open(path).convert("RGB")
    bw, bh = int(W * ZOOM) + 2, int(H * ZOOM) + 2

    def cover(img, w, h):
        s = max(w / img.width, h / img.height)
        img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
        l, t = (img.width - w) // 2, (img.height - h) // 2
        return img.crop((l, t, l + w, t + h))

    if src.width / src.height > 0.75:
        # square/landscape image: blurred, enlarged copy fills the frame, sharp image sits full-width on top
        im = cover(src, bw, bh).filter(ImageFilter.GaussianBlur(40))
        im = Image.blend(im, Image.new("RGB", im.size, (0, 0, 0)), 0.35)
        fg = src.resize((bw, int(src.height * bw / src.width)), Image.LANCZOS)
        im.paste(fg, (0, int(bh * 0.52 - fg.height / 2)))
    else:
        im = cover(src, bw, bh)
    # shade: darker behind the headline (top) and the caption (centre), lighter elsewhere
    shade = Image.new("L", (1, bh))
    for y in range(bh):
        k = y / bh
        a = 0.30
        a += 0.40 * max(0.0, 1 - abs(k - 0.20) / 0.14)   # headline band
        a += 0.28 * max(0.0, 1 - abs(k - 0.53) / 0.10)   # caption band
        a += 0.25 * max(0.0, (k - 0.85) / 0.15)          # bottom, under the Shorts UI
        shade.putpixel((0, y), int(255 * min(0.85, a)))
    shade = shade.resize((bw, bh))
    return Image.composite(Image.new("RGB", (bw, bh), (0, 0, 0)), im, shade)


def ken_burns(big, progress, direction):
    """Crop a moving window out of the oversized image: zoom in on even scenes, out on odd ones."""
    p = ease_inout(progress)
    z = 1 + (ZOOM - 1) * (p if direction % 2 == 0 else 1 - p)
    cw, ch = W * ZOOM / z, H * ZOOM / z
    pan = (p - 0.5) * (big.width - cw) * 0.6 * (1 if direction % 4 < 2 else -1)
    cx, cy = big.width / 2 + pan, big.height / 2
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return big.resize((W, H), Image.BILINEAR, box=box)


def ease_inout(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def fit_size(draw, text, path, start, max_w):
    size = start
    while size > 40 and draw.textlength(text, font=font(path, size)) > max_w:
        size -= 4
    return size


def wrap(draw, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def render_frames(script, times, total, c, pipe, ep):
    scenes = script["scenes"]
    pal = c["palettes"]
    offset = random.Random(script["title"]).randint(0, len(pal) - 1)
    bgs, photo = [], []
    for i in range(len(scenes)):
        p = next((q for q in (os.path.join(ep, "img", f"scene{i}.{x}") for x in ("jpg", "png"))
                  if os.path.exists(q)), None)
        if p:
            bgs.append(photo_background(p))
            photo.append(True)
        else:
            bgs.append(background(pal[(i + offset) % len(pal)], script["title"] + str(i)))
            photo.append(False)
    ends = [times[i + 1][0] if i + 1 < len(times) else total for i in range(len(times))]

    def bg_at(i, t):
        prog = (t - times[i][0] + (FADE if i else 0)) / (ends[i] - times[i][0] + FADE)
        if photo[i]:
            return ken_burns(bgs[i], prog, i)
        drift = max(0.0, min(1.0, prog))
        ox = int(BG_PAD + (BG_PAD * 0.8) * (drift - 0.5) * (1 if i % 2 else -1))
        oy = int(BG_PAD + (BG_PAD * 0.6) * (drift - 0.5))
        return bgs[i].crop((ox, oy, ox + W, oy + H))
    hl = hex_rgb(c["highlight_color"])
    cap_font, head_font = c["font_caption"], c["font_headline"]

    scene_chunks = []
    for s, (a, b) in zip(scenes, times):
        scene_chunks.append(chunk_words(word_times(s["say"], a, b)))

    n = int(total * FPS) + 1
    for fi in range(n):
        t = fi / FPS
        si = 0
        for i, (a, _) in enumerate(times):
            if t >= a:
                si = i
        a, b = times[si]
        local = t - a

        # background: moving photo (or gradient), crossfading out of the previous scene
        frame = bg_at(si, t)
        if si and local < FADE:
            frame = Image.blend(bg_at(si - 1, t), frame, ease_inout(local / FADE))
        d = ImageDraw.Draw(frame)

        # headline: slides and fades in at the top of each scene
        show = scenes[si].get("show", "").upper()
        if show:
            k = ease_out(local / 0.35)
            hsize = fit_size(d, show, head_font, 92, W - 160) if len(show) < 18 else 80
            hf = font(head_font, hsize)
            lines = wrap(d, show, hf, W - 160)
            y = 380 - int((1 - k) * 60)
            for ln in lines:
                lw = d.textlength(ln, font=hf)
                col = (255, 255, 255) if si else hl
                d.text(((W - lw) / 2, y), ln, font=hf, fill=col, stroke_width=6, stroke_fill=(0, 0, 0))
                y += int(hsize * 1.15)

        # caption: the current 1-3 word chunk, active word highlighted, with a small pop
        active = None
        for ch in scene_chunks[si]:
            if ch[0][1] <= t < ch[-1][2] + 0.08:
                active = ch
        last = scene_chunks[si][-1] if scene_chunks[si] else None
        if active is None and last and last[-1][2] <= t < b + 0.15:
            active = last  # hold the final words through the short gap
        if active:
            text = " ".join(w for w, _, _ in active).upper()
            size = fit_size(d, text, cap_font, 118, W - 140)
            pop = 0.86 + 0.14 * ease_out((t - active[0][1]) / 0.12)
            size = max(40, int(size * pop))
            f = font(cap_font, size)
            total_w = d.textlength(text, font=f)
            x = (W - total_w) / 2
            y = 1020 - size / 2
            for w, ws, we in active:
                word = w.upper()
                col = hl if ws <= t < we + 0.05 else (255, 255, 255)
                d.text((x, y), word, font=f, fill=col, stroke_width=max(6, size // 12), stroke_fill=(0, 0, 0))
                x += d.textlength(word + " ", font=f)

        # handle watermark and a thin progress bar
        hf2 = font(cap_font, 34)
        hw = d.textlength(c["handle"], font=hf2)
        d.text(((W - hw) / 2, 1470), c["handle"], font=hf2, fill=(255, 255, 255), stroke_width=2,
               stroke_fill=(0, 0, 0))
        d.rectangle([0, 0, int(W * t / total), 10], fill=hl)

        pipe.write(frame.tobytes())


# ---------------------------------------------------------------- audio mix + encode

def music_file():
    md = os.path.join(ROOT, "music")
    if os.path.isdir(md):
        tracks = [os.path.join(md, f) for f in os.listdir(md) if f.lower().endswith((".mp3", ".wav", ".m4a"))]
        if tracks:
            return random.choice(tracks)
    return None


def mix_audio(voice, times, total, work, c):
    out = os.path.join(work, "mix.m4a")
    inputs = ["-i", voice]
    music = music_file()
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        mus = f"[1:a]volume={c['music_volume']},atrim=0:{total:.2f}[m]"
    else:
        # soft generated pad: a quiet minor chord through a low-pass, so it never fights the voice
        inputs += ["-f", "lavfi", "-i",
                   f"sine=f=110:d={total:.2f},volume=0.6", "-f", "lavfi", "-i", f"sine=f=130.81:d={total:.2f}",
                   "-f", "lavfi", "-i", f"sine=f=164.81:d={total:.2f}"]
        mus = (f"[1:a][2:a][3:a]amix=inputs=3,lowpass=f=600,tremolo=f=0.25:d=0.4,"
               f"volume={c['music_volume'] * 1.6},afade=t=in:d=1.5,afade=t=out:st={max(0, total - 1.5):.2f}:d=1.5[m]")
    nxt = len([x for x in inputs if x == "-i"])
    # a short whoosh on every scene change after the first
    whoosh = []
    for k, (a, _) in enumerate(times[1:]):
        inputs += ["-f", "lavfi", "-i", "anoisesrc=d=0.35:c=pink:a=0.35"]
        ms = max(0, int((a - 0.15) * 1000))
        whoosh.append(f"[{nxt + k}:a]highpass=f=900,afade=t=in:d=0.2,afade=t=out:st=0.2:d=0.15,"
                      f"volume=0.5,adelay={ms}|{ms}[w{k}]")
    # a soft rising "pop" when each scene's card or label lands
    for k, (a, _) in enumerate(times):
        idx = len([x for x in inputs if x == "-i"])
        inputs += ["-f", "lavfi", "-i", "aevalsrc=0.6*sin(2*PI*(420+2600*t)*t)*exp(-28*t):s=44100:d=0.18"]
        ms = int((a + 0.3) * 1000)
        whoosh.append(f"[{idx}:a]volume=0.35,adelay={ms}|{ms}[w{len(whoosh)}]")
    fc = [mus, "[0:a]aresample=44100,volume=1.0[v]"] + whoosh
    labels = "[v][m]" + "".join(f"[w{k}]" for k in range(len(whoosh)))
    fc.append(f"{labels}amix=inputs={2 + len(whoosh)}:normalize=0,alimiter=limit=0.95[out]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + inputs +
                   ["-filter_complex", ";".join(fc), "-map", "[out]", "-t", f"{total:.2f}",
                    "-c:a", "aac", "-b:a", "192k", out], check=True)
    return out


# ---------------------------------------------------------------- animated styles (anim/)

def fill_anim(scenes):
    """Scripts written before a channel switched to animation have no "anim": guess a simple one."""
    import styles
    kinds = ["character", "object", "place", "object", "character", "object", "character"]
    for i, sc in enumerate(scenes):
        a = sc.get("anim")
        if isinstance(a, dict) and a.get("kind") in styles.KINDS:
            continue
        words = re.findall(r"[a-z]+", (sc["say"] + " " + sc.get("show", "") + " " + sc.get("visual", "")).lower())
        icon = next((w for w in words if w in styles.ICONS), None) or next(
            (w[:-1] for w in words if w.endswith("s") and w[:-1] in styles.ICONS), "question")
        num = re.search(r"\b\d[\d,.]*(?:\s+[a-z%]+)?", sc["say"])
        k = "number" if num else kinds[i % len(kinds)]
        if icon == "question" and k == "object":
            k = "character"
        sc["anim"] = {"kind": k, "icon": None if icon == "question" else icon, "label": "",
                      "mood": "shocked" if i == 0 else ("thinking" if icon == "question" else "happy"),
                      **({"number": num.group(0)} if num else {})}
    return scenes


def node_bin():
    """The Mac app runs without your shell's PATH, so look for Node where nvm and Homebrew put it."""
    import glob, shutil
    found = shutil.which("node")
    if found:
        return found
    cands = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node")), reverse=True)
    cands += ["/opt/homebrew/bin/node", "/usr/local/bin/node"]
    for p in cands:
        if os.access(p, os.X_OK):
            return p
    sys.exit("Node.js not found: install it from nodejs.org (or brew install node) so FlowX can draw the animations")


def render_animated(ep, script, times, total, audio, c, sid):
    scenes = fill_anim(script["scenes"])
    long = bool(script.get("long"))
    data = {"style": sid, "total": total, "fps": FPS, "handle": c["handle"], "title": script["title"], "scenes": [], "wide": long}
    for sc, (a, b) in zip(scenes, times):
        wt = word_times(sc["say"], a, b)
        data["scenes"].append({"say": sc["say"], "show": sc.get("show", ""), "chapter": sc.get("chapter", "") if long else "",
                               "anim": sc["anim"], "start": a, "end": b,
                               "words": [list(w) for w in wt], "chunks": [[list(w) for w in ch] for ch in chunk_words(wt)]})
    data_p = os.path.join(ep, "anim.json")
    json.dump(data, open(data_p, "w"))
    render = os.path.join(ROOT, "anim", "render.mjs")
    silent = os.path.join(ep, "silent.mp4")
    node = node_bin()
    r = subprocess.run([node, render, data_p, silent], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("animation failed: " + (r.stderr or r.stdout)[-600:])
    out = os.path.join(ep, "video.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", audio, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(silent)
    # a still from the first scene for the Videos tab
    subprocess.run([node, render, data_p, os.path.join(ep, "thumb"), "--stills", "1.6s"], capture_output=True)
    for f in os.listdir(ep):
        if f.startswith("thumb-") and f.endswith(".jpg"):
            os.replace(os.path.join(ep, f), os.path.join(ep, "thumb.jpg"))
    if long:
        a, b = times[0]
        clean_p = os.path.join(ep, "anim-clean.json")             # same scenes, no subtitles or headline on top
        json.dump(dict(data, clean=True, shiftX=380), open(clean_p, "w"))
        subprocess.run([node, render, clean_p, os.path.join(ep, "yt"), "--stills", f"{a + (b - a) * .7:.2f}s"], capture_output=True)
        os.remove(clean_p)
        still = next((os.path.join(ep, f) for f in os.listdir(ep) if f.startswith("yt-") and f.endswith(".jpg")), None)
        if still:
            youtube_thumb(still, script.get("thumb_text") or script["title"], os.path.join(ep, "yt_thumb.jpg"), c)
            os.remove(still)
    return out


def youtube_thumb(still, text, out, c):
    """1280x720 thumbnail for a long video: the full-frame scene, darkened on the left, 2-4 huge words there."""
    im = Image.open(still).convert("RGB").resize((1280, 720), Image.LANCZOS)
    shade = Image.new("L", (1280, 720), 0)
    sd = ImageDraw.Draw(shade)
    for x in range(760):                                           # dark on the left, clear by the middle
        sd.line([(x, 0), (x, 720)], fill=int(205 * (1 - x / 760) ** 1.4))
    im = Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, shade)
    d = ImageDraw.Draw(im)
    words = text.upper().split()
    size, lines = 150, []
    while size > 60:
        f = font(c["font_headline"], size)
        lines, cur = [], ""
        for w in words:
            n = (cur + " " + w).strip()
            if d.textlength(n, font=f) > 600 and cur:
                lines.append(cur); cur = w
            else:
                cur = n
        lines.append(cur)
        if len(lines) <= 3 and max(d.textlength(l, font=f) for l in lines) <= 600:
            break
        size -= 8
    y = 360 - len(lines) * size * 1.05 / 2
    for i, ln in enumerate(lines):
        d.text((48, y + i * size * 1.05), ln, font=f, fill=(255, 225, 77) if i == len(lines) - 1 else (255, 255, 255),
               stroke_width=max(6, size // 14), stroke_fill=(0, 0, 0))
    im.save(out, quality=90)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    ep = os.path.abspath(sys.argv[1])
    if ep.endswith(".json"):
        ep = os.path.dirname(ep)
    script = json.load(open(os.path.join(ep, "script.json")))
    if script.get("clip"):  # a clip of a YouTube video: rebuild it from its source, never animate it
        import clip
        print(f"  re-cutting clip ...", flush=True)
        print(f"  done  {clip.build(ep)}")
        return
    c = cfg()
    import channels, styles
    try:
        ch = channels.get(channels.channel_of(ep))
    except KeyError:
        ch = {}
    c["handle"] = ch.get("handle", "")
    # a style picked for this video wins, then the channel's style
    sid = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--style=")), None) \
        or (script.get("style") if script.get("style") in styles.IDS else None) or styles.of_channel(ch)
    if sid not in styles.IDS:
        sid = styles.DEFAULT
    animated = styles.animated(sid)
    if not animated and any(s.get("visual") for s in script["scenes"]) and "--no-images" not in sys.argv:
        import images
        images.generate(ep)
    print(f"  voice ...", flush=True)
    voice, times, total = build_voice(script["scenes"], ep, c)
    total += 0.6
    json.dump({"scenes": times, "total": total}, open(os.path.join(ep, "timing.json"), "w"), indent=1)
    print(f"  audio mix ... ({total:.1f}s)", flush=True)
    audio = mix_audio(voice, times, total, ep, c)
    if animated:
        print(f"  animating ({styles.get(sid)['name']}) ...", flush=True)
        out = render_animated(ep, script, times, total, audio, c, sid)
        os.remove(audio)
        print(f"  done  {out}  ({total:.1f}s)")
        return
    out = os.path.join(ep, "video.mp4")
    print(f"  frames + encode ...", flush=True)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
         "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
         "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    render_frames(script, times, total, c, enc.stdin, ep)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("ffmpeg failed")
    os.remove(audio)
    print(f"  done  {out}  ({total:.1f}s)")


if __name__ == "__main__":
    main()
