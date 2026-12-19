"""ai.py - the AI that writes FlowX's scripts. Pick one on the Setup page, using your own key:

    claude   Claude by Anthropic: an API key from console.anthropic.com
    openai   ChatGPT by OpenAI:  an API key from platform.openai.com
    gemini   Gemini by Google:   an API key from aistudio.google.com
    ollama   a model running on this computer with Ollama (ollama.com): free, no key
    cli      the `claude` command (a Claude plan, no key)

secrets.json holds "ai" (which one) and "<name>_api_key". The env vars ANTHROPIC_API_KEY, OPENAI_API_KEY and
GEMINI_API_KEY work too. With no choice saved, the first key found is used, then the `claude` command.
Model names can be set with "<name>_model" in secrets.json; if a model is retired, the newest one is picked.
"""
import json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request

import channels

PROVIDERS = {
    "claude": {"label": "Claude", "env": "ANTHROPIC_API_KEY", "model": "claude-sonnet-5-5"},
    "openai": {"label": "ChatGPT", "env": "OPENAI_API_KEY", "model": "gpt-5-mini"},
    "gemini": {"label": "Gemini", "env": "GEMINI_API_KEY", "model": "gemini-2.5-flash"},
}


LEAN_SYSTEM = ("You write scripts, titles and translations for a YouTube video app. Follow the instructions exactly "
               "and reply with only what is asked for, usually JSON.")


THINK = True  # set False for simple jobs (translation): local models answer much faster without "thinking"


class AIError(Exception):
    pass


def ollama_url():
    return (os.environ.get("OLLAMA_HOST") or channels.secrets().get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")


def ollama_models():
    """Models installed in Ollama on this computer, or [] if Ollama isn't running."""
    try:
        return [m["name"] for m in _get(ollama_url() + "/api/tags", {}).get("models", [])]
    except Exception:
        return []


def key_for(name, sec=None):
    sec = sec if sec is not None else channels.secrets()
    return (os.environ.get(PROVIDERS[name]["env"]) or sec.get(f"{name}_api_key") or "").strip()


def current():
    """Which AI writes the scripts now: claude, openai, gemini, cli, or None if nothing is set up."""
    sec = channels.secrets()
    pick = sec.get("ai")
    if pick in PROVIDERS and key_for(pick, sec):
        return pick
    if pick == "cli" and shutil.which("claude"):
        return "cli"
    if pick == "ollama" and sec.get("ollama_model"):
        return "ollama"
    for name in PROVIDERS:
        if key_for(name, sec):
            return name
    return "cli" if shutil.which("claude") else None


def _post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=900))


def _get(url, headers):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60))


def _version_key(name):
    return [int(x) for x in re.findall(r"\d+", name)]


def _newest(name, key):
    """The newest general-purpose model this key can use (when the saved one stops working)."""
    try:
        if name == "claude":
            ids = [m["id"] for m in _get("https://api.anthropic.com/v1/models?limit=100",
                                         {"x-api-key": key, "anthropic-version": "2023-06-01"}).get("data", [])]
            pick = [i for i in ids if "sonnet" in i] or ids
        elif name == "openai":
            ids = [m["id"] for m in _get("https://api.openai.com/v1/models", {"Authorization": f"Bearer {key}"}).get("data", [])]
            bad = ("audio", "realtime", "image", "tts", "transcribe", "search", "embedding", "instruct", "codex", "nano", "pro", "chat-latest")
            pick = [i for i in ids if re.fullmatch(r"gpt-\d[\w.-]*", i) and not any(b in i for b in bad)
                    and not re.search(r"\d{4}-\d{2}-\d{2}", i)]
        else:
            ms = _get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", {"x-goog-api-key": key}).get("models", [])
            ids = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
            bad = ("lite", "image", "tts", "live", "exp", "preview", "audio")
            pick = [i for i in ids if "flash" in i and not any(b in i for b in bad)]
    except Exception:
        return None
    return sorted(pick, key=_version_key, reverse=True)[0] if pick else None


def _call(name, key, model, prompt):
    if name == "claude":
        d = _post("https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
                  {"model": model, "max_tokens": 16000, "messages": [{"role": "user", "content": prompt}]})
        return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    if name == "openai":
        d = _post("https://api.openai.com/v1/chat/completions", {"Authorization": f"Bearer {key}"},
                  {"model": model, "messages": [{"role": "user", "content": prompt}]})
        return (d.get("choices") or [{}])[0].get("message", {}).get("content") or ""
    d = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", {"x-goog-api-key": key},
              {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
               "generationConfig": {"responseMimeType": "application/json"}})
    parts = (d.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def _error_text(e):
    raw = e.read().decode(errors="replace")
    try:
        err = json.loads(raw).get("error")
        return err.get("message", raw[:300]) if isinstance(err, dict) else str(err or raw[:300])
    except Exception:
        return raw[:300]


def ask_with(name, key, prompt):
    """One message to one AI with one key. Returns the reply text, or raises AIError with a readable reason."""
    if name == "ollama":
        model = key or channels.secrets().get("ollama_model") or ""
        if not model:
            raise AIError("Pick an Ollama model on the Setup page.")
        body = {"model": model, "stream": False, "options": {"num_ctx": 16384},
                "messages": [{"role": "user", "content": prompt}]}
        if not THINK:
            body["think"] = False  # quick jobs like translation: skip the model's slow thinking step
        try:
            try:
                d = _post(ollama_url() + "/api/chat", {}, body)
            except urllib.error.HTTPError as e:
                if e.code == 400 and "think" in body:  # a model without a thinking mode: ask again plainly
                    body.pop("think")
                    d = _post(ollama_url() + "/api/chat", {}, body)
                else:
                    raise
        except urllib.error.HTTPError as e:
            raise AIError(f"Ollama said no ({e.code}): {_error_text(e)}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise AIError(f"Couldn't reach Ollama at {ollama_url()}. Is the Ollama app running? ({e})")
        txt = re.sub(r"<think>.*?</think>", "", d.get("message", {}).get("content", ""), flags=re.S)
        if not txt.strip():
            raise AIError("Ollama sent an empty reply")
        return txt
    if name == "cli":
        # Lean call: no tools, MCP servers, skills or Claude Code system prompt. A plain `claude -p` sends ~45k tokens
        # of that with every call; this sends ~2k, so a Short costs a small fraction of the Claude plan.
        r = subprocess.run(["claude", "-p", prompt, "--output-format", "text", "--tools", "",
                            "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                            "--system-prompt", LEAN_SYSTEM],
                           capture_output=True, text=True, timeout=600, cwd=os.path.expanduser("~"))
        if r.returncode != 0:
            raise AIError("claude failed: " + (r.stderr or r.stdout)[:500])
        return r.stdout
    label = PROVIDERS[name]["label"]
    sec = channels.secrets()
    model = sec.get(f"{name}_model") or PROVIDERS[name]["model"]
    switched = False
    for attempt in range(4):
        try:
            txt = _call(name, key, model, prompt)
            if txt.strip():
                return txt
            raise AIError(f"{label} sent an empty reply")
        except urllib.error.HTTPError as e:
            msg = _error_text(e)
            model_gone = e.code == 404 or (e.code == 400 and "model" in msg.lower())
            if model_gone and not switched:  # model retired or not on this account: use the newest one and remember it
                switched = True
                new = _newest(name, key)
                if new and new != model:
                    model = new
                    sec = channels.secrets()
                    sec[f"{name}_model"] = model
                    channels.save_secrets(sec)
                    continue
            if e.code in (429, 500, 502, 503, 529) and attempt < 3:
                time.sleep(20 * (attempt + 1))
                continue
            raise AIError(f"{label} said no ({e.code}): {msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                time.sleep(5)
                continue
            raise AIError(f"Couldn't reach {label}: {e}")
    raise AIError(f"{label} failed after several tries")


def ask(prompt):
    """Ask whichever AI is set up. Exits with a readable message when none is, or when it fails."""
    name = current()
    if not name:
        sys.exit("No AI is set up. Open the Setup page and pick Claude, ChatGPT, Gemini or Ollama.")
    try:
        return ask_with(name, "" if name in ("cli", "ollama") else key_for(name), prompt)
    except AIError as e:
        sys.exit(str(e))


if __name__ == "__main__":  # .venv/bin/python ai.py "say hi"  - quick check of the AI that is set up
    print(current())
    print(ask(sys.argv[1] if len(sys.argv) > 1 else 'Reply with the JSON {"ok": true}'))
