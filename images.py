#!/usr/bin/env python3
"""images.py - one AI image per scene from Cloudflare Workers AI (FLUX.1 schnell). Nothing runs locally.

    .venv/bin/python images.py episodes/<channel>/<NNN-slug>

Needs a free Cloudflare account: put the account id and an API token (Workers AI permission) into
FlowX -> Setup. The free tier is 10,000 neurons a day, roughly 170 images. When it runs out, or no key is
set, scenes fall back to the colour backgrounds instead of failing the video.

Writes episodes/.../img/sceneN.jpg. Existing images are kept; delete one to regenerate it.
"""
import base64, json, os, sys, time, urllib.error, urllib.request, zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import channels  # noqa: E402

MODEL = "@cf/black-forest-labs/flux-1-schnell"


class QuotaExhausted(Exception):
    pass


def cloudflare_image(prompt, seed, sec):
    url = f"https://api.cloudflare.com/client/v4/accounts/{sec['cf_account_id']}/ai/run/{MODEL}"
    body = json.dumps({"prompt": prompt[:2000], "steps": 6}).encode()  # this model takes no seed
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {sec['cf_api_token']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:300]
        if e.code == 429 or "neuron" in text.lower() or "limit" in text.lower():
            raise QuotaExhausted(text)
        raise RuntimeError(f"Cloudflare {e.code}: {text}")
    if not data.get("success", True) or "image" not in data.get("result", {}):
        raise RuntimeError(f"Cloudflare said: {json.dumps(data)[:300]}")
    return base64.b64decode(data["result"]["image"])


def test_key(sec):
    """Used by the Setup screen: one tiny request to prove the key works."""
    cloudflare_image("a single red apple on a white table", 1, sec)
    return True


def generate(ep):
    sec = channels.secrets()
    s = json.load(open(os.path.join(ep, "script.json")))
    if not (sec.get("cf_account_id") and sec.get("cf_api_token")):
        print("  no Cloudflare key in Setup - using colour backgrounds", flush=True)
        return
    c = json.load(open(os.path.join(ROOT, "config.json")))
    out_dir = os.path.join(ep, "img")
    os.makedirs(out_dir, exist_ok=True)
    base = zlib.crc32(s["title"].encode()) % 100000
    for i, sc in enumerate(s["scenes"]):
        p = os.path.join(out_dir, f"scene{i}.jpg")
        if not sc.get("visual") or os.path.exists(p):
            continue
        t0 = time.time()
        for attempt in range(3):
            try:
                img = cloudflare_image(f"{sc['visual']}. {c.get('image_style', '')}", base + i, sec)
                open(p, "wb").write(img)
                print(f"  scene {i} image ({time.time() - t0:.0f}s)", flush=True)
                break
            except QuotaExhausted:
                print("  Cloudflare free images used up for today - rest of this video uses colour backgrounds",
                      flush=True)
                return
            except Exception as e:
                print(f"  scene {i} image failed ({e}), {'retrying' if attempt < 2 else 'skipping'}", flush=True)
                time.sleep(3 * (attempt + 1))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    generate(os.path.abspath(sys.argv[1]))
