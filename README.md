# FlowX

FlowX runs faceless YouTube channels from a Mac. Every channel you add gets its own niche and its own
animated style. For each video, an AI writes the script, a free voice on your Mac reads it, the
animation is drawn by code in Chrome, and FlowX uploads it to YouTube.
Describe the channel you want in your own words ("ABCs for little kids with animals", "true scary stories
from old Indian villages") and your AI plans it: name, niche, audience, style and the first 10 topics. Titles and descriptions are
translated into 28 languages, so viewers can read them in their own language.

You bring your own keys: an API key for the AI you like (**Claude, ChatGPT or Gemini**) and a free
**Google Cloud** login for YouTube. Nothing is sent anywhere else.

## What you need

- A Mac (FlowX uses macOS tools for keep-awake and sounds)
- [Homebrew](https://brew.sh)
- Google Chrome
- An API key for one AI:
  - Claude: [console.anthropic.com](https://console.anthropic.com/settings/keys)
  - ChatGPT: [platform.openai.com](https://platform.openai.com/api-keys)
  - Gemini: [aistudio.google.com](https://aistudio.google.com/apikey) (has a free tier)
- A YouTube channel

## Install

```bash
brew install python@3.12 node ffmpeg
git clone https://github.com/<your-name>/FlowX.git ~/FlowX
cd ~/FlowX
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
(cd anim && npm install)
```

Download the voice (about 115 MB):

```bash
mkdir -p voices && cd voices
curl -LO https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/high/en_US-ryan-high.onnx
curl -LO https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/high/en_US-ryan-high.onnx.json
cd ..
```

Start the dashboard:

```bash
.venv/bin/python app.py
```

Then open <http://127.0.0.1:8765>.

## Set it up (Setup page)

1. **Google key for YouTube.** The page walks you through it: create a Google Cloud project, turn on
   YouTube Data API v3 and YouTube Analytics API, make a Desktop app client, and upload its JSON file.
2. **Your AI.** Pick Claude, ChatGPT or Gemini and paste its API key. FlowX sends it one short test
   message to check it. If you have a Claude plan with the `claude` command installed, you can pick
   that instead, with no key.
3. **Optional Cloudflare key**, only for the Picture slideshow style.

Then go to **Channels**. Describe the channel you want and press **Plan it with AI**: your AI fills in
the name, niche and style and lists the first videos. Change anything you like, press **Add**, then
press **Connect** to sign in to the YouTube channel it should post to. Channels for young children are
uploaded as Made for Kids, as YouTube requires. Press
**Allow edits** too if you want FlowX to translate videos that are already uploaded.

## Use it

- **Tonight / Make Shorts**: pick how many videos, then start. The run sheet shows each one live. You
  can also set a daily schedule.
- **Videos**: everything made, with view counts. Watch, edit the script, remake, or upload by hand.
- **5-minute videos**: longer videos with chapters.
- **Earnings**: subscribers, views, watch hours and revenue per channel.

## Video styles

Block City 3D, Soft 3D, Explainer, Cutaway, Entropy, Block world, POV: You Decide, Town Fable, What If,
Motion Doc, Toon Story, and Picture slideshow (needs the Cloudflare key). Pick one per channel so your
channels don't look alike.

## Limits

- **Uploads arrive private, about 6 a day,** until Google approves your project's free
  [audit and quota extension](https://support.google.com/youtube/contact/yt_api_form). Until then
  FlowX keeps making videos and uploads the rest at the next run.
- **Your AI's usage** is billed to your own key (Gemini's free tier has a daily limit). A Short uses a
  few requests.
- **Monetization** needs the YouTube Partner Program for each channel. YouTube doesn't pay for
  repetitive mass-produced content, so give every channel its own niche, and check facts.

## Keep these private

`secrets.json` (your AI and Cloudflare keys), `client_secret.json` (your Google key) and
`accounts/` (your YouTube logins) stay on your Mac. They're in `.gitignore`, so they're never committed.

## Files

| file | does |
| --- | --- |
| `app.py`, `web/index.html` | the dashboard (127.0.0.1:8765, this Mac only) |
| `night.py` | runs and schedules the video making |
| `ai.py` | talks to Claude, ChatGPT or Gemini with your key |
| `write_script.py` | the AI writes each script |
| `make_video.py`, `make_long.py`, `anim/` | voice, animation and encoding |
| `upload.py`, `yt_auth.py`, `translate.py`, `earnings.py` | YouTube upload, sign-in, translations, analytics |
| `clip.py` | turns a YouTube video you have rights to into Shorts |

The animation renderer is based on iart-ai/javascript-animation-skills (MIT). Three.js and Noto Emoji
are included under their own licences (`anim/vendor`).

## Licence

MIT
