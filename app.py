#!/usr/bin/env python3
"""app.py - the FlowX dashboard. Open http://127.0.0.1:8765 (the FlowX app does this for you).

Tonight (run sheet + start/stop), Videos, Channels (add, connect YouTube, niche, on/off), Earnings, Setup
(Google + Cloudflare keys). Listens on this Mac only.
"""
import datetime as dt, json, os, re, shutil, subprocess, sys, threading

if sys.platform == "win32" and not sys.flags.utf8_mode and __name__ == "__main__":
    # Windows: run in UTF-8 mode (and pass it to every step) so translations and emoji read and write correctly
    os.environ["PYTHONUTF8"] = "1"
    sys.exit(subprocess.call([sys.executable, "-X", "utf8", *sys.argv]))

from flask import Flask, abort, jsonify, request, send_from_directory

import channels
import night
import styles
import yt_auth

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
app = Flask(__name__, static_folder=os.path.join(ROOT, "web"), static_url_path="/static")
N = night.Night()
_jobs = {}


def cid_ok(cid):
    if not re.fullmatch(r"[a-z0-9-]{1,40}", cid) or cid not in {c["id"] for c in channels.load()}:
        abort(404)
    return cid


def _job(key, args):
    _jobs[key] = "running"
    r = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)
    lines = (r.stdout + r.stderr).strip().splitlines()
    _jobs[key] = ("done: " if r.returncode == 0 else "failed: ") + (lines[-1] if lines else "")


@app.get("/")
def index():
    r = send_from_directory(os.path.join(ROOT, "web"), "index.html")
    r.headers["Cache-Control"] = "no-store"  # always the newest dashboard after an update
    return r


@app.get("/favicon.ico")
def favicon():
    return send_from_directory(os.path.join(ROOT, "web", "brand"), "favicon.ico")


@app.get("/brand/<name>")
def brand(name):
    if not re.fullmatch(r"logo-\d+\.png|favicon\.ico", name):
        abort(404)
    return send_from_directory(os.path.join(ROOT, "web", "brand"), name)


# ---------------------------------------------------------------- tonight

def upload_limit():
    """Which YouTube upload limits are hit right now, and when FlowX tries again.
    Each channel has its own limit (YouTube does not publish it; it lifts within a day). The app also has
    a daily allowance that resets at midnight US Pacific time."""
    from zoneinfo import ZoneInfo
    pt = ZoneInfo("America/Los_Angeles")
    now = dt.datetime.now(dt.timezone.utc)
    try:
        q = json.load(open(os.path.join(ROOT, "quota.json")))
    except (OSError, ValueError):
        q = {}
    day_start = now.astimezone(pt).replace(hour=0, minute=0, second=0, microsecond=0)
    project = False
    if q.get("project"):
        project = dt.datetime.fromisoformat(q["project"]).astimezone(pt) >= day_start
    reset = (day_start + dt.timedelta(days=1)).astimezone().replace(tzinfo=None)
    limited = {}
    for cid, when in (q.get("channels") or {}).items():
        t = dt.datetime.fromisoformat(when)
        if now - t < dt.timedelta(hours=24):
            limited[cid] = {"since": t.astimezone().replace(tzinfo=None).isoformat(timespec="minutes"),
                            "waiting": len(night.not_uploaded(cid))}
    s = night.load_settings()
    nxt = None
    if s.get("schedule_on") and s.get("schedule"):
        local = dt.datetime.now()
        for d in (0, 1):
            for hhmm, _n in sorted(s["schedule"]):
                h, m = map(int, hhmm.split(":"))
                t = (local + dt.timedelta(days=d)).replace(hour=h, minute=m, second=0, microsecond=0)
                if t > local and (nxt is None or t < nxt):
                    nxt = t
    return {"project": project, "project_reset": reset.isoformat(timespec="minutes"), "channels": limited,
            "next_run": nxt.isoformat(timespec="minutes") if nxt else None}


@app.get("/api/status")
def status():
    try:
        lim = upload_limit()
    except Exception as e:
        lim = {"error": str(e)}
    return jsonify(N.status() | {"jobs": _jobs, "limit": lim})


@app.post("/api/start")
def start():
    b = request.get_json(silent=True) or {}
    pick = b.get("channels") or ([b["channel"]] if b.get("channel") else None)
    if pick:
        known = {c["id"] for c in channels.load()}
        pick = [c for c in pick if c in known] or None
    return jsonify(ok=N.start(total=int(b["total"]) if b.get("total") else None, only=pick))


@app.post("/api/stop")
def stop():
    N.stop()
    return jsonify(ok=True)


@app.route("/api/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        s, b = night.load_settings(), request.get_json()
        s["total_videos"] = max(1, min(100, int(b.get("total_videos", 20))))
        s["stop_at"] = b["stop_at"] if re.fullmatch(r"\d\d:\d\d", b.get("stop_at", "")) else "07:00"
        s["spread"] = bool(b.get("spread", True))
        s["gap_minutes"] = max(0, min(600, int(b.get("gap_minutes", 10))))
        s["public"] = bool(b.get("public"))
        if "schedule_on" in b:
            s["schedule_on"] = bool(b.get("schedule_on"))
            slots = []
            for t, n in (b.get("schedule") or [])[:4]:
                if re.fullmatch(r"\d\d:\d\d", str(t)) and int(n or 0) > 0:
                    slots.append([t, max(1, min(20, int(n)))])
            s["schedule"] = slots or s.get("schedule")
            s["schedule_gap"] = max(0, min(240, int(b.get("schedule_gap", 30))))
        if "daily_cap" in b:
            s["daily_cap"] = max(1, min(20, int(b.get("daily_cap") or 7)))
        night.save_settings(s)
    return jsonify(night.load_settings())


# ---------------------------------------------------------------- channels

def channel_view(c):
    eps = night.episodes(c["id"])
    made = [e for e in eps if os.path.exists(os.path.join(e, "video.mp4"))]
    waiting = night.not_uploaded(c["id"])
    yt_p = os.path.join(ROOT, "accounts", c["id"], "channel.json")
    yt = json.load(open(yt_p)) if os.path.exists(yt_p) else None
    sid = styles.of_channel(c)
    return c | {"style": sid, "style_name": styles.get(sid)["name"],
                "signed_in": channels.signed_in(c["id"]), "can_edit": yt_auth.can_edit(c["id"]), "youtube": yt, "made": len(made),
                "uploaded": len(made) - len(waiting), "waiting": len(waiting)}


@app.get("/api/channels")
def list_channels():
    return jsonify([channel_view(c) for c in channels.load()])


PLAN_PROMPT = """Someone wants a faceless YouTube Shorts channel made by FlowX. Each video is a narrated, animated
explainer under a minute (a voice reads the script over code-drawn animation; no real footage, no face).

What they asked for, in their own words:
{idea}

Their other channels (don't overlap with these): {others}

Styles FlowX can animate (id: look):
{styles}

Turn their idea into a channel plan that will work for this kind of video. Keep their idea; sharpen it into one
clear niche a viewer can describe in a sentence. If their idea needs real footage, a face, reuploaded clips, or
breaks YouTube's rules, say so in "note" and steer it to the closest version FlowX can make well.

Reply with ONLY this JSON:
{{"name": "a short, catchy channel name (max 24 characters, no emoji)",
  "niche": "one sentence: what every video on the channel is about (max 140 characters)",
  "audience": "who it is for and what they enjoy (max 120 characters)",
  "style": "the style id that fits best",
  "why_style": "one short sentence on why that style fits",
  "topics": ["10 specific first video topics, each a few words"],
  "for_kids": true or false (true only if the videos are made for young children),
  "note": "anything they should know in one or two short sentences, or an empty string"}}"""


@app.post("/api/channels/plan")
def plan_channel():
    """Let the user's own AI turn a free description into a channel plan (name, niche, audience, style, topics)."""
    import ai
    idea = ((request.get_json() or {}).get("idea") or "").strip()[:1500]
    if len(idea) < 3:
        return jsonify(ok=False, error="Write a few words about the channel you want."), 400
    name = ai.current()
    if not name:
        return jsonify(ok=False, error="Set up an AI on the Setup page first (Claude, ChatGPT or Gemini)."), 400
    chs = channels.load()
    others = "; ".join(f"{c['name']}: {c.get('niche', '')}" for c in chs) or "none"
    sty = "\n".join(f"- {x['id']}: {x['desc']}" for x in styles.STYLES
                     if x["id"] != "photo" or channels.secrets().get("cf_api_token"))
    try:
        txt = ai.ask_with(name, "" if name in ("cli", "ollama") else ai.key_for(name), PLAN_PROMPT.format(idea=idea, others=others, styles=sty))
        m = re.search(r"\{.*\}", re.sub(r"^```(json)?|```$", "", txt.strip(), flags=re.M), re.S)
        p = json.loads(m.group(0))
    except ai.AIError as e:
        return jsonify(ok=False, error=str(e)[:400]), 400
    except Exception:
        return jsonify(ok=False, error="The AI's answer didn't come back in the right shape. Press Plan it again."), 400
    plan = {"name": str(p.get("name", "")).strip()[:60] or "New channel",
            "niche": str(p.get("niche", "")).strip()[:300],
            "audience": str(p.get("audience", "")).strip()[:200],
            "style": p.get("style") if p.get("style") in styles.IDS else styles.suggest(styles.of_channel(x) for x in chs),
            "why_style": str(p.get("why_style", "")).strip()[:200],
            "topics": [str(t).strip()[:120] for t in (p.get("topics") or []) if str(t).strip()][:15],
            "for_kids": p.get("for_kids") is True,
            "note": str(p.get("note", "")).strip()[:600]}
    return jsonify(ok=True, plan=plan)


@app.post("/api/channels")
def add_channel():
    b = request.get_json() or {}
    name, niche = b.get("name", "").strip()[:60], b.get("niche", "").strip()[:300]
    if not name or not niche:
        return jsonify(ok=False, error="A channel needs a name and a niche."), 400
    handle = b.get("handle", "").strip()[:40] or "@" + re.sub(r"[^a-z0-9]", "", name.lower())
    if not handle.startswith("@"):
        handle = "@" + handle
    chs = channels.load()
    c = {"id": channels.make_id(name), "name": name, "handle": handle, "niche": niche,
         "audience": b.get("audience", "").strip()[:200], "enabled": True, "kids": bool(b.get("kids")),
         "topics": [str(t).strip()[:120] for t in (b.get("topics") or []) if str(t).strip()][:30],
         "style": b["style"] if b.get("style") in styles.IDS else styles.suggest(styles.of_channel(x) for x in chs)}
    chs.append(c)
    channels.save(chs)
    return jsonify(ok=True, channel=channel_view(c))


@app.patch("/api/channels/<cid>")
def edit_channel(cid):
    cid_ok(cid)
    b = request.get_json() or {}
    chs = channels.load()
    for c in chs:
        if c["id"] == cid:
            for k, lim in (("name", 60), ("handle", 40), ("niche", 300), ("audience", 200)):
                if k in b:
                    c[k] = str(b[k]).strip()[:lim]
            if "enabled" in b:
                c["enabled"] = bool(b["enabled"])
            if b.get("style") in styles.IDS:
                c["style"] = b["style"]
            if "topics" in b:
                c["topics"] = [t.strip() for t in b["topics"] if t.strip()][:200]
    channels.save(chs)
    return jsonify(ok=True)


@app.delete("/api/channels/<cid>")
def remove_channel(cid):
    cid_ok(cid)
    channels.save([c for c in channels.load() if c["id"] != cid])
    shutil.rmtree(os.path.join(ROOT, "accounts", cid), ignore_errors=True)  # its YouTube login; videos are kept
    return jsonify(ok=True)


@app.post("/api/channels/<cid>/connect")
def connect_channel(cid):
    cid_ok(cid)
    if not os.path.exists(os.path.join(ROOT, "client_secret.json")):
        return jsonify(ok=False, error="Add your Google key in Setup first."), 400
    threading.Thread(target=_job, args=(f"connect {cid}", ["yt_auth.py", cid]), daemon=True).start()
    return jsonify(ok=True)


def _long_batch(key, cids, topic):
    """Make one 5-minute video per channel, one channel at a time, showing progress in _jobs[key]."""
    names = {c["id"]: c["name"] for c in channels.load()}
    done = []
    for n, cid in enumerate(cids, 1):
        _jobs[key] = f"running: {n} of {len(cids)}, {names.get(cid, cid)}: starting"
        p = subprocess.Popen([sys.executable, "make_long.py", cid, *([topic] if topic else [])], cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        last = ""
        for ln in p.stdout:
            ln = ln.strip()
            if ln:
                last = ln
                _jobs[key] = f"running: {n} of {len(cids)}, {names.get(cid, cid)}: {ln[:140]}"
        p.wait()
        done.append(f"{names.get(cid, cid)}: {'done' if p.returncode == 0 else 'failed'} ({last[:120]})")
    _jobs[key] = "done: " + "; ".join(done)


@app.post("/api/long")
def long_batch():
    body = request.get_json(silent=True) or {}
    known = {c["id"] for c in channels.load()}
    cids = [c for c in (body.get("channels") or [c["id"] for c in channels.load() if c.get("enabled", True)]) if c in known]
    if not cids:
        return jsonify(ok=False, error="No channels picked.")
    if any(str(v).startswith("running") for k, v in _jobs.items() if k.startswith("5-minute")):
        return jsonify(ok=False, error="5-minute videos are already being made. Wait for them to finish.")
    topic = str(body.get("topic", "")).strip()[:200]
    threading.Thread(target=_long_batch, args=("5-minute videos", cids, topic), daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/channels/<cid>/long")
def long_video(cid):
    cid_ok(cid)
    topic = str((request.get_json(silent=True) or {}).get("topic", "")).strip()[:200]
    if any(str(v).startswith("running") for k, v in _jobs.items() if k.startswith("5-minute")):
        return jsonify(ok=False, error="5-minute videos are already being made. Wait for them to finish.")
    threading.Thread(target=_long_batch, args=("5-minute videos", [cid], topic), daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/channels/<cid>/unlabel")
def unlabel_channel(cid):
    if not yt_auth.can_edit(cid):
        return jsonify(ok=False, error="Press Connect on this channel first, so FlowX may edit its videos.")
    threading.Thread(target=_job, args=(f"remove AI label {cid}", ["fix_labels.py", cid]), daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/channels/<cid>/disconnect")
def disconnect_channel(cid):
    """Forget this channel's YouTube login on this Mac (to switch it to another YouTube channel, Connect again)."""
    cid_ok(cid)
    shutil.rmtree(os.path.join(ROOT, "accounts", cid), ignore_errors=True)
    return jsonify(ok=True)


@app.get("/api/styles")
def list_styles():
    used = {}
    for c in channels.load():
        used.setdefault(styles.of_channel(c), []).append(c["name"])
    return jsonify([s | {"sample": os.path.exists(os.path.join(ROOT, "anim", "previews", s["id"] + ".mp4")), "used_by": used.get(s["id"], [])} for s in styles.STYLES])


@app.get("/styles/<sid>.jpg")
def style_preview(sid):
    if sid not in styles.IDS:
        abort(404)
    return send_from_directory(os.path.join(ROOT, "anim", "previews"), sid + ".jpg")


@app.get("/styles/<sid>.mp4")
def style_sample(sid):
    """A short sample video of the style (the same 14-second script in every style)."""
    if sid not in styles.IDS or not os.path.exists(os.path.join(ROOT, "anim", "previews", sid + ".mp4")):
        abort(404)
    return send_from_directory(os.path.join(ROOT, "anim", "previews"), sid + ".mp4")


# ---------------------------------------------------------------- setup

@app.get("/api/setup")
def setup():
    sec = channels.secrets()
    import ai
    cur = ai.current()
    return jsonify(claude=bool(shutil.which("claude")), ai=cur,
                   ai_label=({"cli": "Claude (claude command)", "ollama": f"Ollama ({sec.get('ollama_model', '')})"}.get(cur)
                             or ai.PROVIDERS[cur]["label"]) if cur else "",
                   ollama_models=ai.ollama_models(), ollama_model=sec.get("ollama_model", ""),
                   ai_keys={n: bool(ai.key_for(n, sec)) for n in ai.PROVIDERS},
                   ffmpeg=bool(shutil.which("ffmpeg")),
                   google=os.path.exists(os.path.join(ROOT, "client_secret.json")),
                   cloudflare=bool(sec.get("cf_account_id") and sec.get("cf_api_token")),
                   cf_account_id=sec.get("cf_account_id", ""))


@app.post("/api/setup/google")
def setup_google():
    f = request.files.get("file")
    if not f:
        return jsonify(ok=False, error="Choose the JSON file you downloaded."), 400
    try:
        data = json.loads(f.read(200_000))
    except Exception:
        return jsonify(ok=False, error="That isn't a JSON file."), 400
    if "installed" not in data:
        return jsonify(ok=False, error="This key isn't a 'Desktop app' OAuth client. Create one of type Desktop app."), 400
    p = os.path.join(ROOT, "client_secret.json")
    json.dump(data, open(p, "w"))
    os.chmod(p, 0o600)
    return jsonify(ok=True)


@app.post("/api/setup/cloudflare")
def setup_cloudflare():
    b = request.get_json() or {}
    acc, tok = b.get("account_id", "").strip(), b.get("token", "").strip()
    if not re.fullmatch(r"[0-9a-f]{32}", acc):
        return jsonify(ok=False, error="The account ID is 32 letters and numbers (Workers AI page, right side)."), 400
    if len(tok) < 20:
        return jsonify(ok=False, error="Paste the API token you created."), 400
    import images
    try:
        images.test_key({"cf_account_id": acc, "cf_api_token": tok})
    except Exception as e:
        return jsonify(ok=False, error=f"Cloudflare refused it: {str(e)[:200]}"), 400
    sec = channels.secrets()
    sec.update(cf_account_id=acc, cf_api_token=tok)
    channels.save_secrets(sec)
    return jsonify(ok=True)


@app.post("/api/setup/ai")
def setup_ai():
    """Save which AI writes the scripts, and its key after one short test message."""
    import ai
    b = request.get_json() or {}
    name, key = b.get("ai", ""), (b.get("key") or "").strip()
    sec = channels.secrets()
    if name == "cli":
        if not shutil.which("claude"):
            return jsonify(ok=False, error="The claude command isn't installed on this Mac."), 400
        sec["ai"] = "cli"
        channels.save_secrets(sec)
        return jsonify(ok=True)
    if name == "ollama":
        model = (b.get("model") or "").strip()
        if not model:
            return jsonify(ok=False, error="Pick a model. No models? Install Ollama from ollama.com, then run: ollama pull qwen3:8b"), 400
        try:
            ai.ask_with("ollama", model, 'Reply with only this JSON: {"ok": true}')
        except ai.AIError as e:
            return jsonify(ok=False, error=str(e)[:400]), 400
        sec = channels.secrets()
        sec.update({"ai": "ollama", "ollama_model": model})
        channels.save_secrets(sec)
        return jsonify(ok=True)
    if name not in ai.PROVIDERS:
        return jsonify(ok=False, error="Pick Claude, ChatGPT, Gemini or Ollama."), 400
    key = key or ai.key_for(name, sec)  # no new key: switch to the one already saved
    if len(key) < 20:
        return jsonify(ok=False, error=f"Paste your {ai.PROVIDERS[name]['label']} API key."), 400
    try:
        ai.ask_with(name, key, 'Reply with only this JSON: {"ok": true}')
    except ai.AIError as e:
        return jsonify(ok=False, error=str(e)[:400]), 400
    sec = channels.secrets()
    sec.update({"ai": name, f"{name}_api_key": key})
    channels.save_secrets(sec)
    return jsonify(ok=True)


# ---------------------------------------------------------------- videos + earnings

@app.get("/api/videos")
def videos():
    names = {c["id"]: c["name"] for c in channels.load()}
    out = []
    for cid in names:
        for f in night.all_episodes(cid):
            s = json.load(open(os.path.join(f, "script.json")))
            vid = os.path.join(f, "video.mp4")
            up = os.path.join(f, "upload.json")
            u = (json.load(open(up)) if os.path.exists(up) else {}).get(cid)
            thumb = next((x for x in (("yt_thumb.jpg",) if s.get("long") else ()) + ("thumb.jpg", "img/scene0.jpg", "img/scene0.png")
                          if os.path.exists(os.path.join(f, x))), "")
            out.append({"channel": cid, "channel_name": names[cid], "slug": os.path.basename(f),
                        "title": s.get("title", ""), "hook": s.get("hook_score"), "video": os.path.exists(vid),
                        "thumb": thumb, "upload": u, "style": styles.get(s.get("style", "photo"))["name"] if s.get("style") else "",
                        "style_id": s.get("style") or "", "clip": bool(s.get("clip")), "long": bool(s.get("long")),
                        "cleaned": os.path.exists(os.path.join(f, "cleaned.json")),
                        "t": os.path.getmtime(vid if os.path.exists(vid) else os.path.join(f, "script.json"))})
    out.sort(key=lambda x: -x["t"])
    for o in out:
        o["made"] = dt.datetime.fromtimestamp(o.pop("t")).strftime("%d %b %H:%M")
    return jsonify(out)


_views = {"t": 0, "data": {}}


@app.get("/api/views")
def views():
    """{video id: {"views", "likes", "comments"}} for every uploaded video, from YouTube. Kept for 10 minutes;
    each channel costs 1 unit of the daily YouTube allowance per 50 videos."""
    import time
    if time.time() - _views["t"] < 600 and request.args.get("fresh") != "1":
        return jsonify(_views["data"])
    from googleapiclient.discovery import build
    from yt_auth import creds
    data = {}
    for c in channels.load():
        cid = c["id"]
        if not channels.signed_in(cid):
            continue
        ids = []
        for f in night.all_episodes(cid):
            try:
                u = json.load(open(os.path.join(f, "upload.json"))).get(cid)
            except (OSError, ValueError):
                continue
            if u and u.get("id"):
                ids.append(u["id"])
        try:
            yt = build("youtube", "v3", credentials=creds(cid))
            for k in range(0, len(ids), 50):
                for v in yt.videos().list(part="statistics", id=",".join(ids[k:k + 50])).execute().get("items", []):
                    st = v.get("statistics", {})
                    data[v["id"]] = {"views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                                     "comments": int(st.get("commentCount", 0))}
        except Exception as e:
            print(f"views for {cid} skipped: {e}", flush=True)
    _views.update(t=time.time(), data=data)
    return jsonify(data)


@app.get("/media/<cid>/<slug>/<path:name>")
def media(cid, slug, name):
    cid_ok(cid)
    if not re.fullmatch(r"[a-z0-9-]+", slug) or name not in ("video.mp4", "thumb.jpg", "yt_thumb.jpg", "img/scene0.jpg", "img/scene0.png"):
        abort(404)
    return send_from_directory(_folder(cid, slug), name)


def _folder(cid, slug):
    """Where an episode lives: episodes/ for Shorts, videos/ for 5-minute videos."""
    for base in ("episodes", "videos"):
        f = os.path.join(ROOT, base, cid, slug)
        if os.path.isdir(f):
            return f
    return os.path.join(ROOT, "episodes", cid, slug)


def _ep(cid, slug):
    cid_ok(cid)
    folder = _folder(cid, slug)
    if not re.fullmatch(r"[a-z0-9-]+", slug) or not os.path.exists(os.path.join(folder, "script.json")):
        abort(404)
    return folder


def _make(key, folder):
    _job(key, ["make_video.py", folder])


@app.route("/api/videos/<cid>/<slug>/script", methods=["GET", "PUT"])
def video_script(cid, slug):
    """See or edit an episode's script. Editing keeps each scene's animation plan; remake=true re-renders."""
    folder = _ep(cid, slug)
    p = os.path.join(folder, "script.json")
    s = json.load(open(p))
    if request.method == "GET":
        return jsonify(title=s.get("title", ""), description=s.get("description", ""), tags=s.get("tags", []),
                       scenes=[{"say": x.get("say", ""), "show": x.get("show", "")} for x in s["scenes"]],
                       own=bool(s.get("own")), style=styles.get(s.get("style") or "photo")["name"])
    b = request.get_json() or {}
    new = [x for x in b.get("scenes", []) if str(x.get("say", "")).strip()][:12]
    if not new:
        return jsonify(ok=False, error="A script needs at least one scene with words."), 400
    old = s["scenes"]
    s["scenes"] = [(old[i] if i < len(old) else {}) | {"say": str(x["say"]).strip()[:600], "show": str(x.get("show", "")).strip()[:40]}
                   for i, x in enumerate(new)]
    s["title"] = str(b.get("title", s.get("title", ""))).strip()[:100] or s.get("title", "")
    s["description"] = str(b.get("description", s.get("description", ""))).strip()[:4000]
    json.dump(s, open(p, "w"), indent=1)
    if b.get("remake"):
        threading.Thread(target=_make, args=(f"remake {slug}", folder), daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/videos/<cid>/<slug>/style")
def video_style(cid, slug):
    """Re-make just this video in another style (the channel's style is not changed)."""
    folder = _ep(cid, slug)
    sid = (request.get_json() or {}).get("style")
    if json.load(open(os.path.join(folder, "script.json"))).get("clip"):
        return jsonify(ok=False, error="This is a clip of a YouTube video, so it has no animation style."), 400
    if sid not in styles.IDS:
        return jsonify(ok=False, error="Unknown style."), 400
    if sid == "photo" and not (channels.secrets().get("cf_api_token")):
        return jsonify(ok=False, error="Picture slideshow needs the Cloudflare key (Setup)."), 400
    p = os.path.join(folder, "script.json")
    s = json.load(open(p))
    s["style"] = sid
    json.dump(s, open(p, "w"), indent=1)
    threading.Thread(target=_make, args=(f"restyle {slug}", folder), daemon=True).start()
    return jsonify(ok=True)


def _own_job(key, cid, text):
    import tempfile
    _jobs[key] = "running: splitting your script into scenes"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(text)
    try:
        r = subprocess.run([sys.executable, "write_script.py", cid, "--text-file", f.name], cwd=ROOT, capture_output=True, text=True)
    finally:
        os.remove(f.name)
    lines = (r.stdout + r.stderr).strip().splitlines()
    if r.returncode != 0 or not lines or not os.path.isdir(lines[-1]):
        _jobs[key] = "failed: " + (lines[-1] if lines else "no output")
        return
    _jobs[key] = "running: making the video"
    _job(key, ["make_video.py", lines[-1]])


@app.post("/api/channels/<cid>/own")
def own_script(cid):
    cid_ok(cid)
    text = str((request.get_json() or {}).get("text", "")).strip()
    if len(text.split()) < 8:
        return jsonify(ok=False, error="Paste a script of at least a couple of sentences."), 400
    threading.Thread(target=_own_job, args=(f"own script for {cid}", cid, text[:6000]), daemon=True).start()
    return jsonify(ok=True)


def _clip_job(key, cid, url, count):
    """Run clip.py and show its latest progress line in the Videos tab."""
    _jobs[key] = "running: starting"
    p = subprocess.Popen([sys.executable, "clip.py", cid, url, "--count", str(count)], cwd=ROOT,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    last = ""
    for line in p.stdout:
        line = line.strip()
        if line:
            last = line
            if not line.startswith("/"):
                _jobs[key] = "running: " + line[:140]
    p.wait()
    _jobs[key] = ("done: clips are in Videos" if p.returncode == 0 else "failed: " + last[-300:])


@app.post("/api/channels/<cid>/clip")
def clip_video(cid):
    cid_ok(cid)
    b = request.get_json() or {}
    url = str(b.get("url", "")).strip()
    if not re.match(r"https?://(www\.|m\.)?(youtube\.com|youtu\.be)/", url):
        return jsonify(ok=False, error="Paste a YouTube link (youtube.com or youtu.be)."), 400
    if not b.get("rights"):
        return jsonify(ok=False, error="Tick the box to confirm it's your video or you have permission to reuse it."), 400
    count = max(1, min(8, int(b.get("count") or 3)))
    threading.Thread(target=_clip_job, args=(f"clips for {cid}", cid, url, count), daemon=True).start()
    return jsonify(ok=True)


@app.delete("/api/videos/<cid>/<slug>")
def delete_video(cid, slug):
    """Delete an episode folder from this Mac (script, voice, video). A copy already on YouTube stays there."""
    cid_ok(cid)
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        abort(404)
    folder = _folder(cid, slug)
    if not os.path.isdir(folder):
        abort(404)
    st = N.status()
    if st.get("running") and any(r.get("folder") and os.path.join(ROOT, r["folder"]) == folder
                                 and r.get("status") in ("writing", "making", "uploading") for r in st.get("sheet", [])):
        return jsonify(ok=False, error="FlowX is working on this video right now. Try again in a minute."), 409
    shutil.rmtree(folder)
    return jsonify(ok=True)


@app.post("/api/upload/<cid>/<slug>")
def upload(cid, slug):
    cid_ok(cid)
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        abort(404)
    if not channels.signed_in(cid):
        return jsonify(ok=False, error="Connect this channel to YouTube first (Channels)."), 400
    folder = _folder(cid, slug)
    # same "Publish public" switch as the runs (it used to fall back to private here)
    public = ["--public"] if night.load_settings().get("public") else []
    threading.Thread(target=_job, args=(f"upload {slug}", ["upload.py", folder, *public]), daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/earnings")
def earnings():
    import earnings as e
    from yt_auth import accounts
    if not accounts():
        return jsonify(rows=[], errors=["No channel is connected to YouTube yet."])
    rows, errors = e.collect(int(request.args.get("days", 28)))
    return jsonify(rows=rows, errors=errors)


@app.post("/api/quit")
def quit_app():
    N.stop()
    threading.Timer(0.5, lambda: os._exit(0)).start()
    return jsonify(ok=True)


def _schedule_loop():
    """Daily runs at set times (e.g. 2 videos per account at 09:00 and 1 at 15:00). A slot missed while the Mac was asleep
    or busy still runs if it is less than 3 hours late; each slot runs at most once a day."""
    import time
    while True:
        try:
            s = night.load_settings()
            if s.get("schedule_on") and not N.status().get("running"):
                now = dt.datetime.now()
                done = s.get("schedule_done") or []
                for t, n in s.get("schedule") or []:
                    h, m = map(int, t.split(":"))
                    at = now.replace(hour=h, minute=m, second=0, microsecond=0)
                    key = f"{now:%Y-%m-%d} {t}"
                    if at <= now < at + dt.timedelta(hours=3) and key not in done:
                        s["schedule_done"] = (done + [key])[-20:]
                        night.save_settings(s)
                        # the number is per account: every switched-on channel gets n videos in this run
                        on = sum(1 for c in channels.load() if c.get("enabled", True)) or 1
                        N.start(total=int(n) * on, gap=int(s.get("schedule_gap", 30)), label=f"{t} run")
                        break
        except Exception as e:
            print("schedule failed:", e, flush=True)
        time.sleep(30)


def _cleanup_loop():
    """Every 6 hours: delete this Mac's copy of videos uploaded more than keep_days ago (YouTube keeps them)."""
    import time, cleanup
    while True:
        try:
            days = int(night.load_settings().get("keep_days", 10))
            if days > 0:
                cleanup.clean(days)
        except Exception as e:
            print("cleanup failed:", e, flush=True)
        time.sleep(6 * 3600)


# ---------------------------------------------------------------- clients (FlowX as a business)

import clients as _clients


@app.get("/clients")
def clients_page():
    r = send_from_directory(os.path.join(ROOT, "web"), "clients.html")
    r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/api/clients")
def clients_list():
    s = _clients.summary()
    s["channels"] = [{"id": c["id"], "name": c["name"], "owner": (_clients.client_of(c["id"]) or {}).get("name", "")}
                     for c in channels.load()]
    return jsonify(s)


@app.post("/api/clients")
def clients_add():
    d = request.get_json(force=True)
    try:
        c = _clients.add(d["name"].strip(), d.get("plan", "starter"), d.get("channels") or [], d.get("delivery", "youtube"),
                         d.get("phone", ""), d.get("email", ""), d.get("price") or None, d.get("notes", ""))
    except (KeyError, ValueError) as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(c)


def _client_ok(client_id):
    if not re.fullmatch(r"[a-z0-9-]{1,40}", client_id) or client_id not in {c["id"] for c in _clients.load()}:
        abort(404)
    return client_id


@app.post("/api/clients/<client_id>/<action>")
def clients_action(client_id, action):
    _client_ok(client_id)
    if action == "pause":
        _clients.update(client_id, status="paused")
    elif action == "resume":
        _clients.update(client_id, status="active")
    elif action == "paid":
        _clients.mark_paid(client_id)
    elif action == "remove":
        _clients.remove(client_id)
    elif action == "report":
        import client_report
        path = client_report.write(client_id)
        return jsonify({"url": "/reports/" + os.path.relpath(path, os.path.join(ROOT, "reports"))})
    else:
        abort(404)
    return jsonify({"ok": True})


@app.get("/reports/<client_id>/<name>")
def client_report_file(client_id, name):
    _client_ok(client_id)
    if not re.fullmatch(r"\d{4}-\d{2}\.html", name):
        abort(404)
    return send_from_directory(os.path.join(ROOT, "reports", client_id), name)


if __name__ == "__main__":
    threading.Thread(target=_cleanup_loop, daemon=True).start()
    threading.Thread(target=_schedule_loop, daemon=True).start()
    print(f"FlowX dashboard: http://127.0.0.1:{PORT}")
    app.run(host="127.0.0.1", port=PORT, threaded=True)
