"""night.py - the overnight run FlowX starts.

Deals the night's videos round-robin across every enabled channel (20 videos over 10 channels = 2 each),
and for each slot: write -> images + video -> upload -> wait. Waits are spread so the uploads land across
the whole night instead of in one burst.

It never stops for one bad video. It holds uploads (and keeps making videos) once YouTube's daily quota
is used up; those go out first thing next run. It stops at the stop time, when the plan is done, after
3 failures in a row, or when you press Stop. The Mac is kept awake only while it runs.
"""
import collections, datetime as dt, json, os, subprocess, sys, threading

import channels
import clients

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
SETTINGS = os.path.join(ROOT, "settings.json")
DEFAULTS = {"total_videos": 20, "stop_at": "07:00", "spread": True, "gap_minutes": 10, "public": False, "keep_days": 10,
            "schedule_on": False, "schedule": [["09:00", 3], ["15:00", 3]], "schedule_gap": 30, "schedule_done": [],
            "daily_cap": 7}
MAKE_MINUTES = 3  # rough time to write + render one video, used when spreading


def keep_awake():
    """Stop the computer sleeping during a run. Returns a function that lets it sleep again."""
    if sys.platform == "darwin":
        p = subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
        return p.terminate
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        return lambda: k.SetThreadExecutionState(0x80000000)
    return lambda: None


def load_settings():
    s = dict(DEFAULTS)
    if os.path.exists(SETTINGS):
        s.update(json.load(open(SETTINGS)))
    return s


def save_settings(s):
    json.dump(s, open(SETTINGS, "w"), indent=1)


def episodes(cid):
    d = channels.episode_dir(cid)
    return [os.path.join(d, x) for x in sorted(os.listdir(d)) if os.path.exists(os.path.join(d, x, "script.json"))]


def long_episodes(cid):
    d = channels.long_dir(cid)
    return [os.path.join(d, x) for x in sorted(os.listdir(d)) if os.path.exists(os.path.join(d, x, "script.json"))]


def all_episodes(cid):
    """Shorts (episodes/) and 5-minute videos (videos/) together."""
    return episodes(cid) + long_episodes(cid)


def unrendered(cid):
    for f in episodes(cid):
        if os.path.exists(os.path.join(f, "cleaned.json")) or os.path.exists(os.path.join(f, "upload.json")):
            continue  # already on YouTube (its file may have been cleaned up to save space)
        if not os.path.exists(os.path.join(f, "video.mp4")):
            return f
    return None


def _is_long(f):
    try:
        return bool(json.load(open(os.path.join(f, "script.json"))).get("long"))
    except (OSError, ValueError):
        return False


def shorts_uploaded_today(cid):
    """Shorts this account has put on YouTube today (5-minute videos don't count)."""
    today, n = dt.date.today(), 0
    for f in episodes(cid):
        up = os.path.join(f, "upload.json")
        if os.path.exists(up) and dt.date.fromtimestamp(os.path.getmtime(up)) == today and not _is_long(f):
            n += 1
    return n


def shorts_made_today(cid):
    today = dt.date.today()
    return sum(1 for f in episodes(cid) if not _is_long(f)
               and dt.date.fromtimestamp(os.path.getmtime(os.path.join(f, "script.json"))) == today)


def daily_cap():
    return max(1, int(load_settings().get("daily_cap", 7)))


def delivery_of(cid):
    """How a channel's videos leave this Mac: "youtube" (yours, or a client's channel), "files", or "instagram"."""
    c = clients.client_of(cid)
    return (c or {}).get("delivery", "youtube")


def files_client(cid):
    """True when this channel's videos go out some other way than a YouTube upload (files or Instagram)."""
    return delivery_of(cid) in ("files", "instagram")


def not_uploaded(cid):
    out = []
    for f in all_episodes(cid):
        if os.path.exists(os.path.join(f, "delivered.json")) or os.path.exists(os.path.join(f, "instagram.json")):
            continue
        up = os.path.join(f, "upload.json")
        if os.path.exists(os.path.join(f, "video.mp4")) and cid not in (json.load(open(up)) if os.path.exists(up) else {}):
            out.append(f)
    return out


class Night:
    def __init__(self):
        self.lock = threading.Lock()
        self.log = collections.deque(maxlen=800)
        self.running = False
        self.step = "idle"
        self.sheet = []  # the run sheet: one row per planned video
        self.made = self.uploaded = self.held = 0
        self.next_at = self.started_at = self.deadline = None
        self.stop_reason = ""
        self.quota_hit = False   # the app's daily allowance is gone: hold every channel
        self.limited = set()     # channels that hit their own upload limit: hold just those
        self._stop = threading.Event()
        self._proc = None

    def status(self):
        return {"running": self.running, "step": self.step, "made": self.made, "uploaded": self.uploaded,
                "held": self.held, "planned": len(self.sheet), "next_at": self.next_at, "started_at": self.started_at,
                "deadline": self.deadline, "stop_reason": self.stop_reason, "quota_hit": self.quota_hit, "limited": sorted(self.limited),
                "sheet": self.sheet, "log": list(self.log)[-250:]}

    def start(self, total=None, only=None, gap=None, label="night"):
        with self.lock:
            if self.running:
                return False
            self._total, self._only, self._gap, self._label = total, only, gap, label
            self.running, self.made, self.uploaded, self.held, self.stop_reason = True, 0, 0, 0, ""
            self.quota_hit = False
            self.limited = set()
            self.sheet = []
            self._stop.clear()
            self.started_at = dt.datetime.now().isoformat(timespec="seconds")
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def stop(self):
        self._stop.set()
        p = self._proc
        if p and p.poll() is None:
            p.terminate()
        self.say("stop requested")

    def say(self, msg):
        line = f"{dt.datetime.now():%H:%M:%S}  {msg}"
        self.log.append(line)
        os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
        with open(os.path.join(ROOT, "logs", f"night-{dt.date.today()}.log"), "a") as f:
            f.write(line + "\n")

    def _cmd(self, *args):
        """Run one pipeline script, streaming its output into the log. Returns (exit_code, last_line)."""
        self._proc = subprocess.Popen([PY, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True, bufsize=1)
        last = ""
        for ln in self._proc.stdout:
            ln = ln.rstrip()
            if ln:
                last = ln
                self.say("   " + ln[-300:])
        code = self._proc.wait()
        self._proc = None
        return (code if not self._stop.is_set() else -1), last

    def _upload(self, folder, cid, public, row=None):
        if delivery_of(cid) == "instagram":  # a website client: post it as a Reel on their Instagram
            if row is not None:
                row["status"] = "posting to Instagram"
            code, _ = self._cmd("cloud.py", "post", folder)
            if row is not None:
                row["status"] = {0: "posted to Instagram", 4: "Instagram disconnected"}.get(code, "Instagram failed")
            if code == 0:
                self.uploaded += 1
            else:
                self.held += 1
            return
        if files_client(cid):  # the client posts it themselves: hand over the file instead of uploading
            code, _ = self._cmd("deliver.py", folder)
            if row is not None:
                row["status"] = "delivered" if code == 0 else "delivery failed"
            if code == 0:
                self.uploaded += 1
            return
        if not _is_long(folder) and shorts_uploaded_today(cid) >= daily_cap():
            self.held += 1
            if row is not None:
                row["status"] = "waits for tomorrow"
            return
        if self.quota_hit or cid in self.limited or not channels.signed_in(cid):
            self.held += 1
            if row is not None:
                row["status"] = "held" if (self.quota_hit or cid in self.limited) else "not signed in"
            return
        self.step = "uploading"
        if row is not None:
            row["status"] = "uploading"
        code, _ = self._cmd("upload.py", folder, *(["--public"] if public else []))
        up = os.path.join(folder, "upload.json")
        if code == 0 and os.path.exists(up):
            self.uploaded += 1
            if row is not None:
                row["status"], row["url"] = "uploaded", f"https://youtube.com/shorts/{json.load(open(up))[cid]['id']}"
        elif code == 3:
            try:
                q = json.load(open(os.path.join(ROOT, "quota.json")))
            except (OSError, ValueError):
                q = {}
            self.held += 1
            if cid in q.get("channels", {}):
                self.limited.add(cid)
                self.say(f"'{cid}' hit YouTube's upload limit - its videos wait; other channels keep uploading")
            else:
                self.quota_hit = True
                self.say("YouTube's daily upload quota is used up - videos keep being made and wait for the next run")
            if row is not None:
                row["status"] = "held"
        elif row is not None:
            row["status"] = "upload failed"

    def _run(self):
        s = load_settings()
        try:  # website clients first: new sign-ups, payments and Instagram connections become channels
            import cloud
            if cloud.configured():
                self.say(cloud.sync(quiet=True))
        except BaseException as e:  # the website being down must never stop a run
            self.say(f"website sync skipped: {e}")
        only = [self._only] if isinstance(self._only, str) else (self._only or [])
        # the channels picked on the Make videos page, otherwise every switched-on channel
        chans = [c for c in channels.load() if c["id"] in only] if only else \
            [c for c in channels.load() if c.get("enabled", True)]
        awake = keep_awake()
        try:
            if not chans:
                self.stop_reason = "no enabled channels - add one in Channels"
                return
            h, m = map(int, s["stop_at"].split(":"))
            now = dt.datetime.now()
            deadline = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if deadline <= now:
                deadline += dt.timedelta(days=1)
            self.deadline = deadline.isoformat(timespec="minutes")
            total = int(self._total or s["total_videos"])
            # strict turns: video 1 for one channel, video 2 for the next, and so on. The channel with the fewest
            # videos made today goes first, so a morning run and an afternoon run of 3 over 2 channels end up 3 + 3.
            # each account makes at most daily_cap Shorts a day, counted on its own
            cap = daily_cap()
            room = {c["id"]: max(0, cap - shorts_made_today(c["id"])) for c in chans}
            # a paying client's channel gets only its plan's share for today (the month's Shorts spread evenly)
            for c in chans:
                plan_room = clients.room_today(c["id"])
                if plan_room is not None and plan_room < room[c["id"]]:
                    room[c["id"]] = plan_room
                    if plan_room == 0:
                        self.say(f"[{c['name']}] has today's share of its plan (or is paused) - skipped")
            order = sorted(chans, key=lambda c: -room[c["id"]])
            plan = []
            while len(plan) < total and any(room.values()):
                for c in order:
                    if len(plan) < total and room[c["id"]] > 0:
                        plan.append(c); room[c["id"]] -= 1
            full = [c["name"] for c in chans if shorts_made_today(c["id"]) >= cap]
            if full:
                self.say(f"already made {cap} Shorts today, so skipped: {', '.join(full)}")
            total = len(plan)
            self.sheet = [{"slot": i + 1, "channel": c["id"], "name": c["name"], "title": "", "status": "queued",
                           "url": ""} for i, c in enumerate(plan)]
            self.say(f"{getattr(self, '_label', 'night')} started: {total} videos over {len(chans)} channel(s), stop by {deadline:%a %H:%M}")
            try:
                import cleanup
                if int(s.get("keep_days", 10)) > 0:
                    gone, freed = cleanup.clean(int(s.get("keep_days", 10)))
                    if gone:
                        self.say(f"cleaned {len(gone)} old video(s) off this Mac ({freed / 1e6:.0f} MB); they stay on YouTube")
            except Exception as e:  # cleanup must never stop a night
                self.say(f"cleanup skipped: {e}")
            try:  # old videos get YouTube translations a few at a time (15 per channel per run), alongside the run
                from yt_auth import can_edit
                if any(can_edit(c["id"]) for c in chans):
                    subprocess.Popen([PY, os.path.join(ROOT, "translate_old.py"), "--max=15"], cwd=ROOT,
                                     stdout=open(os.path.join(ROOT, "translate_old.log"), "a"), stderr=subprocess.STDOUT)
            except Exception as e:
                self.say(f"translating old videos skipped: {e}")

            # 1. last night's leftovers go out first
            backlog = [(f, c["id"]) for c in chans if channels.signed_in(c["id"]) or files_client(c["id"])
                       for f in not_uploaded(c["id"])]
            if backlog:
                self.say(f"uploading {len(backlog)} video(s) left over from before")
                for f, cid in backlog:
                    if self._stop.is_set() or self.quota_hit:
                        break
                    if cid in self.limited:
                        self.held += 1
                        continue
                    self._upload(f, cid, s["public"])

            # 2. tonight's plan
            fails = 0
            for i, row in enumerate(self.sheet):
                if self._stop.is_set():
                    break
                if dt.datetime.now() >= deadline:
                    self.stop_reason = "stop time reached"
                    break
                cid = row["channel"]
                ch = channels.get(cid)
                folder = unrendered(cid)
                if folder:
                    self.say(f"[{row['name']}] finishing unrendered {os.path.basename(folder)}")
                else:
                    self.step, row["status"] = "writing script", "writing"
                    topics = ch.get("topics") or []
                    code, folder = self._cmd("write_script.py", cid, *topics[:1])
                    if code != 0 or not os.path.isdir(folder):
                        row["status"] = "script failed"
                        fails += 1
                        if fails >= 3:
                            break
                        continue
                    if topics:
                        chs = channels.load()
                        for c in chs:
                            if c["id"] == cid:
                                c["topics"] = c.get("topics", [])[1:]
                        channels.save(chs)
                row["title"] = json.load(open(os.path.join(folder, "script.json")))["title"]
                row["folder"] = os.path.relpath(folder, ROOT)

                self.step, row["status"] = "making video", "making"
                code, _ = self._cmd("make_video.py", folder)
                if code != 0:
                    row["status"] = "video failed"
                    fails += 1
                    if fails >= 3 or self._stop.is_set():
                        break
                    continue
                self.made += 1
                fails = 0
                row["status"] = "made"
                self._upload(folder, cid, s["public"], row)

                left = len(self.sheet) - i - 1
                if left and not self._stop.is_set():
                    if getattr(self, "_gap", None) is not None:  # a scheduled run: fixed gap
                        wait = int(self._gap) * 60
                    elif s.get("spread", True):
                        room = (deadline - dt.datetime.now()).total_seconds() - left * MAKE_MINUTES * 60
                        wait = max(0, room / left)
                    else:
                        wait = int(s.get("gap_minutes", 10)) * 60
                    wait = min(wait, 90 * 60)
                    if wait > 5:
                        self.next_at = (dt.datetime.now() + dt.timedelta(seconds=wait)).isoformat(timespec="seconds")
                        self.step = "waiting"
                        self.say(f"next video at {self.next_at[11:16]}")
                        self._stop.wait(wait)
                        self.next_at = None
            if fails >= 3:
                self.stop_reason = "stopped after 3 failures in a row - check the log"
            elif self._stop.is_set():
                self.stop_reason = "stopped by you"
            elif not self.stop_reason:
                self.stop_reason = "night's plan done"
        except Exception as e:
            self.stop_reason = f"crashed: {e}"
            self.say(self.stop_reason)
        finally:
            for r in self.sheet:
                if r["status"] in ("queued", "writing", "making", "uploading"):
                    r["status"] = "skipped" if r["status"] == "queued" else "stopped"
            self.say(f"night over: {self.made} made, {self.uploaded} uploaded, {self.held} waiting - {self.stop_reason}")
            awake()
            self.running, self.step, self.next_at = False, "idle", None
