#!/usr/bin/env python3
"""write_script.py - have Claude write the next episode, then score its hook.

    .venv/bin/python write_script.py my-channel                  # the AI picks a fresh topic in that channel's niche
    .venv/bin/python write_script.py my-channel "why we yawn"    # you pick the topic
    .venv/bin/python write_script.py my-channel --text-file my.txt   # your own script, words kept exactly

Uses Gemini when a Gemini API key is saved (Setup page, or GEMINI_API_KEY), otherwise the `claude` command
in headless mode (a Claude plan, no API key). Scores hooks with the yt-script skill's scorer when installed. A hook scoring under MIN_HOOK gets one rewrite. Writes episodes/<channel>/<NNN-slug>/script.json
and prints the folder.
"""
import json, os, re, subprocess, sys

import channels
import styles

ROOT = os.path.dirname(os.path.abspath(__file__))
HOOKSCORE = os.path.expanduser("~/.claude/skills/yt-script/hookscore.py")
TITLECHECK = os.path.expanduser("~/.claude/skills/yt-package/title.py")
MIN_HOOK = 65      # hooks below this get rewritten, up to HOOK_TRIES times
HOOK_TRIES = 3
MIN_TITLE = 85

PROMPT = """You write scripts for a faceless YouTube Shorts channel.

Channel: {name}
Niche: {niche}
Audience: {audience}
Topic: {topic}
Already made (do NOT repeat these topics): {done}
{insights}
Write ONE Short of about {secs} seconds spoken (roughly {words} words total across all scenes).

Rules:
- Only well-established, checkable facts. No invented statistics, studies or numbers. If you are not sure, leave it out.
- Plain words a 10-year-old and an 80-year-old can both follow, which also translate cleanly into other languages: short sentences, no slang or memes, explain any science word in the same sentence, no graphic gore.
- The first scene's "say" is the hook: 9-24 words, says "you" early, opens a question the viewer can't close yet, no greeting, no channel intro.
- 5 to 7 scenes. Each "say" is 1-2 short spoken sentences. Each "show" is 1-4 words of on-screen headline in CAPS, different words from the "say".
{visual_rule}
- The last scene pays off the hook and loops back to the first line if possible. No "like and subscribe".
- Title under 60 characters, contains a concrete detail. Description: 2 plain sentences then 3-4 hashtags including #shorts.
- "comment": one short question posted as the first comment, about the video's topic, that viewers will want to answer (an opinion or a guess, not "did you like it").

Reply with ONLY this JSON, no code fences, no commentary:
{{"slug": "short-kebab-case", "title": "...", "description": "...", "tags": ["...", "..."], "comment": "...",
  "scenes": [{{"say": "...", "show": "...", {scene_extra}}}]}}"""

LONG_PROMPT = """You write scripts for a faceless YouTube channel's long videos: about 5 minutes, landscape, animated.

Channel: {name}
Niche: {niche}
Audience: {audience}
Topic: {topic}
Already made (do NOT repeat these topics): {done}
{insights}
Write ONE video of about 5 minutes spoken (roughly 950-1050 words across all scenes; the narrator speaks about 200 words a minute).

Rules:
- Only well-established, checkable facts. No invented statistics, studies, quotes or numbers. If you are not sure, leave it out.
- Plain words a 10-year-old and an 80-year-old can both follow, which also translate cleanly into other languages: short sentences, no slang or memes, explain any science word in the same sentence, no graphic gore.
- Scene 1's "say" is the hook: 12-30 words, says "you" early, opens a question the viewer can't close yet. No greeting, no channel intro.
- Scene 2 tells the viewer, in one sentence, what they will know by the end.
- 32 to 42 scenes. Each "say" is 1-3 spoken sentences (20-35 words). Each "show" is 1-4 words of on-screen headline in CAPS, different words from the "say".
- Group the scenes into 4 to 6 chapters. Every scene has "chapter": the chapter's name in 2-5 words (sentence case), the same for every scene in that chapter.
- Keep people watching: end every chapter on a small open question the next chapter answers, and put one surprising turn in the middle.
- The last chapter pays off the hook. The final scene invites viewers to subscribe in one natural sentence tied to the topic (never "smash that like button").
{visual_rule}
- Title under 70 characters with a concrete detail. Description: 3 plain sentences, no hashtags.
- "thumb_text": 2-4 words for the thumbnail, different from the title, that make people curious.
- "comment": one short question posted as the first comment that viewers will want to answer.

Reply with ONLY this JSON, no code fences, no commentary:
{{"slug": "short-kebab-case", "title": "...", "description": "...", "tags": ["...", "..."], "thumb_text": "...", "comment": "...",
  "scenes": [{{"say": "...", "show": "...", "chapter": "...", {scene_extra}}}]}}"""

PHOTO_RULE = """- Each scene has a "visual": an English prompt for an AI image generator showing that exact moment as one striking vertical photo. Describe subject, setting, camera angle and lighting in 15-35 words. Main subject in the middle of the frame. No text, letters, logos, famous or real people, gore, or anything a child shouldn't see. Vary the shots (close-up, wide, macro, overhead) across scenes."""
ANIM_EXTRA = '"anim": {"kind": "...", "icon": "...", "label": "...", "mood": "...", "place": "..."}'


def style_bits(sid):
    st = styles.get(sid)
    if not styles.animated(sid):
        return PHOTO_RULE, '"visual": "..."'
    rule = f"- Video style: {st['name']}. Voice and structure: {st['tone']}\n- " + styles.ANIM_RULES
    return rule, ANIM_EXTRA


OWN_PROMPT = """You turn a creator's own script into scenes for an animated YouTube Short.

Channel: {name}
Their script:
<<<
{text}
>>>

Rules:
- Keep the spoken words EXACTLY as written, in order. Do not add, drop, reword or "improve" any spoken sentence.
  Section labels like Hook:, Voiceover:, Ending:, CTA: are not spoken. A "Visual:" or similar note is direction
  for the animation, not spoken: use it to choose the visuals.
- Split the spoken words into 4 to 8 scenes at natural sentence breaks. Each "show" is 1-4 words of on-screen headline in CAPS.
{visual_rule}
- Title under 60 characters, from the script's idea. Description: 2 plain sentences then 3-4 hashtags including #shorts.

Reply with ONLY this JSON, no code fences, no commentary:
{{"slug": "short-kebab-case", "title": "...", "description": "...", "tags": ["...", "..."],
  "scenes": [{{"say": "...", "show": "...", {scene_extra}}}]}}"""


def own_script(ch, text):
    """The creator's words, split into scenes and given visuals. Returns the new episode folder."""
    sid = styles.of_channel(ch)
    visual_rule, scene_extra = style_bits(sid)
    s = ask_claude(OWN_PROMPT.format(name=ch["name"], text=text.strip()[:6000], visual_rule=visual_rule, scene_extra=scene_extra))
    s["style"], s["own"] = sid, True
    s["hook_score"] = hook_score(s["scenes"][0]["say"])["verdict"]
    return save_episode(ch, better_title(s))


def save_episode(ch, s):
    _, last = done_topics(ch["id"])
    slug = re.sub(r"[^a-z0-9-]", "", s.pop("slug", "episode").lower())[:40] or "episode"
    base = channels.long_dir(ch["id"]) if s.get("long") else channels.episode_dir(ch["id"])
    folder = os.path.join(base, f"{last + 1:03d}-{slug}")
    os.makedirs(folder, exist_ok=True)
    json.dump(s, open(os.path.join(folder, "script.json"), "w"), indent=1)
    return folder


def done_topics(cid):
    # Shorts and 5-minute videos share one numbering and one topic list, so nothing repeats
    out, last = [], 0
    for ep in (channels.episode_dir(cid), channels.long_dir(cid)):
        for d in sorted(os.listdir(ep)):
            p = os.path.join(ep, d, "script.json")
            if os.path.exists(p):
                out.append(json.load(open(p))["title"])
                last = max(last, int(d[:3]) if d[:3].isdigit() else 0)
    return out, last


def gemini_key():
    return (os.environ.get("GEMINI_API_KEY") or channels.secrets().get("gemini_api_key") or "").strip()


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/"


def _gemini_models(key):
    """Newest Flash models this key can use, best first (used when the saved model name stops working)."""
    import urllib.request
    req = urllib.request.Request(GEMINI_URL + "models?pageSize=200", headers={"x-goog-api-key": key})
    ms = json.load(urllib.request.urlopen(req, timeout=60)).get("models", [])
    ok = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
    flash = [m for m in ok if "flash" in m and "lite" not in m and "image" not in m and "tts" not in m
             and "live" not in m and "exp" not in m and "preview" not in m]
    return sorted(flash, key=lambda m: [int(x) if x.isdigit() else 0 for x in re.findall(r"\d+", m)], reverse=True) or ok


def ask_gemini(prompt, key=None):
    """One Gemini call with the user's own API key. Returns the reply text."""
    import urllib.request, urllib.error
    key = key or gemini_key()
    sec = channels.secrets()
    model = os.environ.get("GEMINI_MODEL") or sec.get("gemini_model") or "gemini-2.5-flash"
    body = json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}}).encode()
    for attempt in range(4):
        req = urllib.request.Request(GEMINI_URL + f"models/{model}:generateContent", data=body,
                                     headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            d = json.load(urllib.request.urlopen(req, timeout=300))
            parts = (d.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
            txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            if txt.strip():
                return txt
            raise RuntimeError("Gemini sent an empty reply: " + json.dumps(d)[:300])
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            try:
                msg = json.loads(msg)["error"]["message"]
            except Exception:
                msg = msg[:400]
            if e.code == 404 and attempt == 0:      # model retired: switch to the newest Flash and remember it
                names = _gemini_models(key)
                if names and names[0] != model:
                    model = names[0]
                    sec["gemini_model"] = model
                    channels.save_secrets(sec)
                    continue
            if e.code in (429, 500, 503) and attempt < 3:
                import time
                time.sleep(20 * (attempt + 1))
                continue
            sys.exit(f"Gemini failed ({e.code}): {msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                continue
            sys.exit(f"Gemini failed: {e}")
    sys.exit("Gemini failed after several tries")


def ask_ai(prompt):
    """Gemini when a Gemini key is saved, otherwise the `claude` command (a Claude plan, no API key)."""
    if gemini_key():
        return ask_gemini(prompt)
    r = subprocess.run(["claude", "-p", prompt, "--output-format", "text", "--tools", ""],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        sys.exit("claude failed: " + (r.stderr or r.stdout)[:500])
    return r.stdout


def ask_claude(prompt, want=dict):
    """Ask the AI (Gemini or Claude, see ask_ai) and parse the JSON it returns."""
    txt = ask_ai(prompt).strip()
    txt = re.sub(r"^```(json)?|```$", "", txt, flags=re.M).strip()
    m = re.search(r"\[.*\]" if want is list else r"\{.*\}", txt, re.S)
    if not m:
        sys.exit("The AI did not return JSON:\n" + txt[:800])
    return json.loads(m.group(0))


def title_score(title):
    """The yt-package skill's title check: length, mobile cut, vague words, concrete detail. 0-100."""
    if not os.path.exists(TITLECHECK):
        return {"score": 100, "issues": []}
    r = subprocess.run([sys.executable, "-I", TITLECHECK, "--json", "--title", title], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)[0]
    except Exception:
        return {"score": 100, "issues": []}


TITLE_PROMPT = """Here is a YouTube Short script (JSON):
{script}

Its title "{title}" is weak: {issues}

Write 5 better titles for it. Each under 55 characters, the subject in the first 35 characters, a concrete
detail from the script (a number, name or place that is IN the script - never invent one), no hype words
(insane, crazy, amazing, mind-blowing), at most one word in caps, not a copy of the on-screen words.
Reply with ONLY a JSON list of 5 strings."""


def better_title(s):
    """Score the title; if weak, ask for 5 alternatives and keep the best-scoring one."""
    sc = title_score(s["title"])
    if sc["score"] < MIN_TITLE or any(k in ("vague", "shouting") for k, _ in sc.get("issues", [])):
        issues = "; ".join(f"{k}: {v}" for k, v in sc.get("issues", [])) or "too plain"
        try:
            alts = ask_claude(TITLE_PROMPT.format(script=json.dumps(s)[:5000], title=s["title"], issues=issues), want=list)
            for t in alts:
                if isinstance(t, str) and t.strip():
                    c = title_score(t.strip())
                    if c["score"] > sc["score"]:
                        s["title"], sc = t.strip(), c
        except (Exception, SystemExit) as e:
            print("  title retry failed:", e)
    s["title_score"] = sc["score"]
    print(f"  title {sc['score']}: {s['title']}")
    return s


def insights(cid):
    """What has worked on this channel so far: its most and least watched uploads (at least 2 days old).
    Cached for a day in accounts/<cid>/insights.json. Empty when the channel isn't connected yet."""
    import time
    p = os.path.join(ROOT, "accounts", cid, "insights.json")
    try:
        if time.time() - os.path.getmtime(p) < 86400:
            return json.load(open(p))
    except (OSError, ValueError):
        pass
    if not channels.signed_in(cid):
        return {}
    try:
        import datetime as dt
        from googleapiclient.discovery import build
        from yt_auth import creds
        yt = build("youtube", "v3", credentials=creds(cid))
        ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
        pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, tok = [], None
        while len(ids) < 200:
            r = yt.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=tok).execute()
            ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
            tok = r.get("nextPageToken")
            if not tok:
                break
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).isoformat()
        vids = []
        for k in range(0, len(ids), 50):
            for v in yt.videos().list(part="statistics,snippet", id=",".join(ids[k:k + 50])).execute().get("items", []):
                if v["snippet"]["publishedAt"] < cutoff:
                    vids.append((int(v["statistics"].get("viewCount", 0)), v["snippet"]["title"]))
        vids.sort(reverse=True)
        out = {"best": vids[:5], "worst": vids[-5:] if len(vids) >= 10 else []}
    except Exception as e:  # never stop a script over this
        print(f"  (couldn't read the channel's past views: {e})")
        return {}
    json.dump(out, open(p, "w"), indent=1)
    return out


def insights_text(cid):
    i = insights(cid)
    if not i.get("best"):
        return ""
    t = "\nWhat has worked on this channel (most views first) - lean towards these kinds of angles and hooks:\n"
    t += "".join(f"- {v:,} views: {title}\n" for v, title in i["best"])
    if i.get("worst"):
        t += "What flopped - avoid these kinds of angles:\n" + "".join(f"- {v:,} views: {title}\n" for v, title in i["worst"])
    return t


def hook_score(line):
    if not os.path.exists(HOOKSCORE):  # scorer not installed: accept the hook instead of rewriting it
        return {"verdict": 100, "band": "?", "formula": "?"}
    r = subprocess.run([sys.executable, "-I", HOOKSCORE, "--json", "--hook", line], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)[0]
    except Exception:
        return {"verdict": 0, "band": "?", "formula": "?"}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    c = json.load(open(os.path.join(ROOT, "config.json")))
    ch = channels.get(sys.argv[1])
    if len(sys.argv) > 3 and sys.argv[2] == "--text-file":
        print(own_script(ch, open(sys.argv[3]).read()))
        return
    args = [a for a in sys.argv[2:] if a != "--long"]
    long = "--long" in sys.argv
    topic = " ".join(args) or "you choose: the most surprising topic in the niche that is not on the list below"
    done, last = done_topics(ch["id"])
    secs = c.get("target_seconds", 40)
    sid = styles.of_channel(ch)
    visual_rule, scene_extra = style_bits(sid)
    prompt = (LONG_PROMPT if long else PROMPT).format(
        visual_rule=visual_rule, scene_extra=scene_extra, name=ch["name"], niche=ch["niche"],
        audience=ch.get("audience") or ("curious viewers of every age" if long else "curious Shorts viewers of every age"), topic=topic,
        done="; ".join(done) or "none yet", secs=secs, words=int(secs * 2.5), insights=insights_text(ch["id"]))
    s = ask_claude(prompt)
    score = hook_score(s["scenes"][0]["say"])
    print(f"  hook {score['verdict']} {score['band']} ({score['formula']}): {s['scenes'][0]['say']}")
    tries, weak = 1, [s["scenes"][0]["say"]]
    while score["verdict"] < MIN_HOOK and tries < HOOK_TRIES:
        s2 = ask_claude(prompt + f"\n\nThese first lines scored too low (under {MIN_HOOK}/100): " + " | ".join(weak)
                        + "\nPrevious script:\n" + json.dumps(s)
                        + "\nRewrite the whole script. The first line must name one concrete, surprising detail and make the viewer need the answer.")
        sc2 = hook_score(s2["scenes"][0]["say"])
        tries += 1
        weak.append(s2["scenes"][0]["say"])
        print(f"  retry {sc2['verdict']} {sc2['band']}: {s2['scenes'][0]['say']}")
        if sc2["verdict"] >= score["verdict"]:
            s, score = s2, sc2
    s["hook_score"] = score["verdict"]
    s["style"] = sid
    if long:
        s["long"] = True
    print(save_episode(ch, better_title(s)))


if __name__ == "__main__":
    main()
