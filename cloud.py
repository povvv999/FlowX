#!/usr/bin/env python3
"""cloud.py - FlowX's link to the FlowX Reels website (~/FlowX/site): self-serve clients and Instagram posting.

Clients sign up, pay and connect Instagram on the website. This Mac is the video maker:

    .venv/bin/python cloud.py setup https://yourdomain.in <WORKER_SECRET>   # once (the same secret as the site's)
    .venv/bin/python cloud.py sync        # every run does this: website clients -> FlowX channels + clients
    .venv/bin/python cloud.py post episodes/<channel>/<NNN-slug>             # one Reel -> their Instagram
    .venv/bin/python cloud.py status

sync gives every website client a FlowX channel "ig-<id>" written from what they told the site (business, what
they do, customers, topics) and a clients.json entry with delivery "instagram", switched on only while they have
paid and connected Instagram. Their Instagram login stays in accounts/<channel>/instagram.json (this Mac only).

post: the site hands out a one-time upload link (Supabase Storage), the video goes up, Instagram fetches it,
FlowX waits until Instagram has processed it, publishes it, and tells the site (the client sees it on their
dashboard; the uploaded copy is deleted). With the site in demo mode nothing reaches Instagram: the Reel is
recorded on the dashboard so the whole flow can be tried.

Exit codes: 0 posted, 1 failed, 4 the client's Instagram login no longer works (they must reconnect).
"""
import datetime as dt, hashlib, json, os, sys, time, urllib.error, urllib.parse, urllib.request

import channels
import clients

ROOT = os.path.dirname(os.path.abspath(__file__))
PREFIX = "ig-"


def conf():
    s = channels.secrets()
    return (s.get("cloud_url") or "").rstrip("/"), s.get("cloud_secret") or ""


def configured():
    url, secret = conf()
    return bool(url and secret)


def _http(method, url, body=None, headers=None, raw=None, timeout=60):
    h = dict(headers or {})
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode() or "{}"
            return json.loads(txt) if txt.strip().startswith(("{", "[")) else {"text": txt}
    except urllib.error.HTTPError as e:
        txt = e.read().decode(errors="replace")
        try:
            j = json.loads(txt)
        except ValueError:
            j = {"error": txt[:300]}
        j["_status"] = e.code
        raise CloudError(j) from None


class CloudError(Exception):
    def __init__(self, j):
        self.j = j
        err = j.get("error")
        msg = err.get("message") if isinstance(err, dict) else err
        super().__init__(f"{msg or j} (HTTP {j.get('_status')})")

    @property
    def login_dead(self):
        """Instagram says the token is invalid/expired/revoked (OAuth error 190)."""
        e = self.j.get("error")
        return isinstance(e, dict) and (e.get("code") == 190 or e.get("type") == "OAuthException" and e.get("code") in (102, 190))


def site(method, path, body=None):
    url, secret = conf()
    if not url:
        sys.exit("FlowX isn't linked to the website yet: cloud.py setup <site-url> <worker-secret>")
    return _http(method, f"{url}/api/{path}", body, {"Authorization": f"Bearer {secret}"})


# ------------------------------------------------------------------ sync

def channel_id(client):
    return PREFIX + client["id"].replace("-", "")[:8]


def _niche(c):
    where = f" in {c['city']}" if c.get("city") else ""
    about = (c.get("about") or "").strip().rstrip(".")
    return (f"{c.get('business')}{where}: {about}. Short, genuinely useful tips, myths vs facts and explainers "
            f"that this business's customers care about; facts must be accurate; mention {c.get('business')} once, naturally, "
            f"near the end (no hard selling).")


def sync(quiet=False):
    got = site("GET", "worker/clients")
    from styles import DEFAULT
    chs, cls = channels.load(), clients.load()
    by_ch = {c["id"]: c for c in chs}
    by_cl = {c.get("cloud_id"): c for c in cls if c.get("cloud_id")}
    seen, n_on = set(), 0
    for w in got["clients"]:
        cid = channel_id(w)
        seen.add(w["id"])
        live = w["status"] == "active" and bool(w.get("ig_username")) and bool(w.get("business"))
        n_on += live
        ch = by_ch.get(cid)
        if ch is None:
            ch = {"id": cid, "style": DEFAULT, "topics": []}
            chs.append(ch)
            by_ch[cid] = ch
        ideas = [x.strip(" -•\t") for x in (w.get("ideas") or "").splitlines() if x.strip(" -•\t")]
        ideas_key = hashlib.sha1("\n".join(ideas).encode()).hexdigest()[:12]
        if ch.get("ideas_key") != ideas_key:   # the client changed their topic list: use the new one first
            ch["topics"], ch["ideas_key"] = ideas[:30], ideas_key
        ch.update({"name": w.get("business") or w.get("name") or w["email"], "handle": "@" + (w.get("ig_username") or ""),
                   "niche": _niche(w) if w.get("business") else "", "audience": w.get("audience") or "",
                   "enabled": live, "cloud_id": w["id"]})
        # the Instagram login, kept on this Mac only
        acc = os.path.join(ROOT, "accounts", cid)
        os.makedirs(acc, exist_ok=True)
        p = os.path.join(acc, "instagram.json")
        if w.get("ig_token"):
            json.dump({"ig_user_id": w.get("ig_user_id"), "ig_username": w.get("ig_username"), "ig_token": w["ig_token"],
                       "ig_version": got.get("ig_version", "v27.0"), "demo": w["ig_token"] == "demo"}, open(p, "w"), indent=1)
            os.chmod(p, 0o600)
        elif os.path.exists(p):
            os.remove(p)
        cl = by_cl.get(w["id"])
        if cl is None:
            base = clients.make_id(w.get("business") or w["email"].split("@")[0])
            new_id, n = base, 2
            while new_id in {x["id"] for x in cls}:
                new_id, n = f"{base}-{n}", n + 1
            cl = {"id": new_id, "cloud_id": w["id"], "paid": [],
                  "since": (w.get("created_at") or dt.date.today().isoformat())[:10], "notes": "signed up on the website"}
            cls.append(cl)
            by_cl[w["id"]] = cl
        cl.update({"name": w.get("business") or w.get("name") or w["email"], "plan": w["plan"], "channels": [cid],
                   "delivery": "instagram", "email": w["email"], "status": "active" if live else "paused",
                   "shorts": int(w.get("reels") or 30), "long": 0})
        if w["status"] == "active":   # the website only says active while Razorpay autopay is paid up
            month = dt.date.today().strftime("%Y-%m")
            cl["paid"] = sorted(set(cl.get("paid", [])) | {month})
    for cl in cls:   # deleted on the website: stop their videos, keep their history
        if cl.get("cloud_id") and cl["cloud_id"] not in seen:
            cl["status"] = "paused"
            cl["notes"] = "account deleted on the website"
            for ch in chs:
                if ch["id"] in cl.get("channels", []):
                    ch["enabled"] = False
                    # the privacy policy promises their Instagram access is erased everywhere, this Mac included
                    tok = os.path.join(ROOT, "accounts", ch["id"], "instagram.json")
                    if os.path.exists(tok):
                        os.remove(tok)
    channels.save(chs)
    clients.save(cls)
    msg = f"website: {len(got['clients'])} client(s), {n_on} getting Reels ({got['modes']['instagram']} Instagram, {got['modes']['payments']} payments)"
    if not quiet:
        print(msg)
    return msg


# ------------------------------------------------------------------ post one Reel

def caption(s):
    tags = []
    for t in s.get("tags", []):
        t = "#" + t.lstrip("#").replace(" ", "")
        t = "#reels" if t.lower() == "#shorts" else t
        if t.lower() not in {x.lower() for x in tags}:
            tags.append(t)
    text = f"{s.get('title', '')}\n\n{(s.get('description') or '').strip()}\n\n{' '.join(tags[:8])}".strip()
    return text[:2150]


def _ig(method, ig, path, body=None):
    v = ig.get("ig_version", "v27.0")
    return _http(method, f"https://graph.instagram.com/{v}/{path}", body, {"Authorization": f"Bearer {ig['ig_token']}"})


def post(folder):
    folder = os.path.abspath(folder)
    cid = channels.channel_of(folder)
    cl = clients.client_of(cid)
    if not cl or cl.get("delivery") != "instagram":
        sys.exit(f"'{cid}' is not a website client's channel")
    done = os.path.join(folder, "instagram.json")
    if os.path.exists(done):
        print("already posted:", json.load(open(done)).get("permalink", ""))
        return 0
    p = os.path.join(ROOT, "accounts", cid, "instagram.json")
    if not os.path.exists(p):
        print("this client hasn't connected Instagram")
        return 4
    ig = json.load(open(p))
    s = json.load(open(os.path.join(folder, "script.json")))
    video = os.path.join(folder, "video.mp4")
    if not os.path.exists(video):
        sys.exit("no video.mp4 yet")
    cloud_id = cl["cloud_id"]

    if ig.get("demo"):
        site("POST", "worker/reel", {"client_id": cloud_id, "title": s.get("title", ""), "permalink": ""})
        json.dump({"demo": True, "at": dt.datetime.now().isoformat(timespec="seconds")}, open(done, "w"), indent=1)
        print(f"demo: recorded '{s.get('title')}' on {cl['name']}'s dashboard (nothing sent to Instagram)")
        return 0

    up = {}
    try:
        up = site("POST", "worker/upload", {"client_id": cloud_id, "name": os.path.basename(folder)})
        if up.get("demo"):
            sys.exit("the website's database is in demo mode, so it can't hand Instagram a video link yet")
        print("uploading the video for Instagram to fetch")
        _http("PUT", up["upload_url"], raw=open(video, "rb").read(),
              headers={"Content-Type": "video/mp4", "x-upsert": "true"}, timeout=300)
        print("asking Instagram to make the Reel")
        box = _ig("POST", ig, f"{ig['ig_user_id']}/media", {"media_type": "REELS", "video_url": up["public_url"],
                                                              "caption": caption(s), "share_to_feed": True})
        status = ""
        for _ in range(30):   # Instagram processes the video; usually 30 s to 2 min
            time.sleep(15)
            status = _ig("GET", ig, f"{box['id']}?fields=status_code").get("status_code", "")
            if status in ("FINISHED", "ERROR", "EXPIRED"):
                break
        if status != "FINISHED":
            raise CloudError({"error": f"Instagram couldn't process the video (status {status or 'timeout'})"})
        media = _ig("POST", ig, f"{ig['ig_user_id']}/media_publish", {"creation_id": box["id"]})
        try:
            link = _ig("GET", ig, f"{media['id']}?fields=permalink").get("permalink", "")
        except CloudError:
            link = ""
        site("POST", "worker/reel", {"client_id": cloud_id, "title": s.get("title", ""), "permalink": link,
                                     "media_id": media["id"], "path": up.get("path")})
        json.dump({"id": media["id"], "permalink": link, "at": dt.datetime.now().isoformat(timespec="seconds")},
                  open(done, "w"), indent=1)
        print(f"posted to @{ig.get('ig_username')}: {link or media['id']}")
        return 0
    except CloudError as e:
        dead = e.login_dead
        try:
            site("POST", "worker/problem", {"client_id": cloud_id, "disconnect": dead,
                                            "message": "Instagram login expired - please reconnect" if dead else str(e)[:280]})
        except Exception:
            pass
        print("Instagram:", e)
        return 4 if dead else 1


def status():
    url, _ = conf()
    print("website:", url or "not linked (cloud.py setup <site-url> <worker-secret>)")
    for cl in clients.load():
        if cl.get("delivery") == "instagram":
            ch = cl["channels"][0]
            p = os.path.join(ROOT, "accounts", ch, "instagram.json")
            ig = json.load(open(p)).get("ig_username") if os.path.exists(p) else None
            print(f"  {cl['name']:<28} {cl['plan']:<8} {cl['status']:<7} {('@' + ig) if ig else 'no Instagram'}  "
                  f"Reels this month {clients.shorts_this_month(ch)}/{clients.plan_of(cl)['shorts']}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["setup"] and len(a) == 3:
        sec = channels.secrets()
        sec["cloud_url"], sec["cloud_secret"] = a[1].rstrip("/"), a[2]
        channels.save_secrets(sec)
        print(sync())
    elif a[:1] == ["sync"]:
        sync()
    elif a[:1] == ["post"] and len(a) == 2:
        sys.exit(post(a[1]))
    elif a[:1] == ["status"]:
        status()
    else:
        sys.exit(__doc__)
