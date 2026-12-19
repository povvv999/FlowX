#!/usr/bin/env python3
"""translate.py - YouTube's own translation feature for a video's title and description.

YouTube shows a viewer the title and description in their own language when the video carries a
translation for it (YouTube Studio > Languages; the API's `localizations`). The voice stays English;
YouTube's auto-captions can then be auto-translated by the viewer.

    .venv/bin/python translate.py videos/<channel>/028-...      # print the translations (cached)

Translations are made once by Claude and kept in translations.json in the video's folder.
"""
import json, os, sys

# Indian languages first (the audience the user is after: older viewers who prefer their own language),
# then the biggest languages on YouTube worldwide, so every viewer sees the title in theirs
LANGS = {"hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada", "ml": "Malayalam",
         "mr": "Marathi", "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu", "or": "Odia",
         "es": "Spanish", "pt": "Portuguese", "fr": "French", "de": "German", "it": "Italian",
         "ar": "Arabic", "id": "Indonesian", "ru": "Russian", "ja": "Japanese", "ko": "Korean",
         "tr": "Turkish", "vi": "Vietnamese", "th": "Thai", "fil": "Filipino", "pl": "Polish",
         "nl": "Dutch", "zh-Hans": "Chinese (Simplified)"}
BATCH = 14  # languages per AI call: 2 calls cover all 28 and each reply stays complete

PROMPT = """Translate this YouTube video's title and description for viewers of every age, from children to
grandparents, who prefer their own language. Use simple, everyday spoken words (not formal or bookish), in
each language's own script. Keep names, years and numbers exactly as they are. Each title must stay under 90
characters. Do not add hashtags or emojis.

Title: {title}
Description: {desc}

Languages: {langs}

Reply with ONLY JSON: {{"<code>": {{"title": "...", "description": "..."}}, ...}} using the codes {codes}."""


def localizations(ep, s=None):
    """{lang: {"title", "description"}} for the video in folder `ep`. Languages already made are kept in
    translations.json; only missing ones are asked for. Whatever Claude can't do is simply left out."""
    cache = os.path.join(ep, "translations.json")
    try:
        got = json.load(open(cache))
    except (OSError, ValueError):
        got = {}
    missing = [k for k in LANGS if k not in got]
    if not missing:
        return {k: got[k] for k in LANGS}
    s = s or json.load(open(os.path.join(ep, "script.json")))
    from write_script import ask_claude
    import ai
    ai.THINK = False  # translating needs no reasoning; on Ollama this makes it many times faster
    for i in range(0, len(missing), BATCH):
        part = missing[i:i + BATCH]
        try:
            r = ask_claude(PROMPT.format(title=s["title"], desc=(s.get("description") or "").strip()[:1500],
                                         langs=", ".join(f"{LANGS[k]} ({k})" for k in part), codes=", ".join(part)))
        except (SystemExit, Exception) as e:
            print(f"  translations skipped for {', '.join(part)}: {str(e)[:120]}", flush=True)
            continue
        for k in part:
            v = r.get(k) or {}
            t, d = str(v.get("title") or "").strip(), str(v.get("description") or "").strip()
            if t:
                got[k] = {"title": t[:100], "description": d[:4500]}
        json.dump(got, open(cache, "w"), ensure_ascii=False, indent=1)
    return {k: got[k] for k in LANGS if k in got}


def for_upload(ep, s, desc_tail=""):
    """The `localizations` block for videos.insert/update: each translated description gets the same
    hashtags and chapter times as the English one (`desc_tail`)."""
    return {k: {"title": v["title"], "description": (v["description"].rstrip() + desc_tail)[:5000]}
            for k, v in localizations(ep, s).items()}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    print(json.dumps(localizations(os.path.abspath(sys.argv[1])), ensure_ascii=False, indent=1))
