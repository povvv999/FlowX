#!/usr/bin/env python3
"""client_report.py - the one-page monthly report you send each client (what keeps them paying).

    .venv/bin/python client_report.py <client-id> [YYYY-MM]
    .venv/bin/python client_report.py --all

Writes reports/<client>/<YYYY-MM>.html: every video made for them that month with its link,
their best and weakest videos (from the channel's YouTube insights, when FlowX posts for them),
and what next month brings. Open it in a browser and Print -> Save as PDF to send on WhatsApp/email.
"""
import datetime as dt, html, json, os, sys

import channels
import clients
import night

ROOT = os.path.dirname(os.path.abspath(__file__))


def month_videos(cid, month):
    out = []
    for f in night.all_episodes(cid):
        try:
            made = dt.date.fromtimestamp(os.path.getmtime(os.path.join(f, "script.json")))
            s = json.load(open(os.path.join(f, "script.json")))
        except (OSError, ValueError):
            continue
        if made.strftime("%Y-%m") != month:
            continue
        link, where = "", "made"
        up = os.path.join(f, "upload.json")
        if os.path.exists(up):
            try:
                v = json.load(open(up)).get(cid)
                if v:
                    link = (f"https://youtu.be/{v['id']}" if s.get("long") else f"https://youtube.com/shorts/{v['id']}")
                    where = "posted"
            except ValueError:
                pass
        if os.path.exists(os.path.join(f, "delivered.json")):
            where = "delivered"
        out.append({"date": made.isoformat(), "title": s.get("title", ""), "long": bool(s.get("long")),
                    "link": link, "where": where})
    return sorted(out, key=lambda v: v["date"])


def insights(cid):
    p = os.path.join(ROOT, "accounts", cid, "insights.json")
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return {}


def render(c, month):
    p = clients.plan_of(c)
    e = html.escape
    month_name = dt.datetime.strptime(month, "%Y-%m").strftime("%B %Y")
    blocks, total_s, total_l = [], 0, 0
    for cid in c.get("channels", []):
        try:
            ch = channels.get(cid)
        except KeyError:
            continue
        vids = month_videos(cid, month)
        shorts = [v for v in vids if not v["long"]]
        longs = [v for v in vids if v["long"]]
        total_s += len(shorts); total_l += len(longs)
        def cell(v):
            return f'<a href="{e(v["link"])}">watch</a>' if v["link"] else e(v["where"])
        rows = "".join(
            f"<tr><td>{e(v['date'][8:])} {e(month_name[:3])}</td><td>{'5-min video' if v['long'] else 'Short'}</td>"
            f"<td>{e(v['title'])}</td><td>{cell(v)}</td></tr>"
            for v in vids) or "<tr><td colspan=4>No videos yet this month.</td></tr>"
        ins = insights(cid)
        best = "".join(f"<li><b>{n:,}</b> views — {e(t)}</li>" for n, t in (ins.get("best") or [])[:5])
        perf = f"<h3>What worked best</h3><ol>{best}</ol><p class=note>FlowX reads these every day and writes more " \
               f"videos like your best ones.</p>" if best else ""
        blocks.append(f"<h2>{e(ch['name'])} <span>{e(ch.get('handle', ''))}</span></h2>"
                      f"<p class=note>Topic: {e(ch.get('niche', ''))}</p>"
                      f"<table><tr><th>Date</th><th>Type</th><th>Video</th><th></th></tr>{rows}</table>{perf}")
    n_ch = max(1, len(c.get("channels", [])))
    goal_s, goal_l = p["shorts"] * n_ch, p["long"] * n_ch
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{e(c['name'])} — {month_name}</title>
<style>
 body {{ font: 15px/1.55 "Avenir Next", "Segoe UI", sans-serif; color: #1d1b18; max-width: 820px; margin: 40px auto; padding: 0 24px; }}
 h1 {{ font: 600 30px Georgia, serif; margin: 0; }} h2 {{ margin: 36px 0 4px; font-size: 20px; }} h2 span {{ color: #8a837a; font-weight: 400; font-size: 15px; }}
 h3 {{ margin: 22px 0 6px; font-size: 15px; }} .note {{ color: #6b655d; margin: 2px 0 12px; }}
 .stats {{ display: flex; gap: 14px; margin: 26px 0; }} .stats div {{ flex: 1; background: #f4f1ec; border-radius: 12px; padding: 14px 16px; }}
 .stats b {{ display: block; font-size: 26px; }} table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
 th, td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid #e6e1d9; vertical-align: top; }} th {{ color: #6b655d; font-weight: 500; }}
 a {{ color: #1f5fbf; }} footer {{ margin-top: 40px; color: #8a837a; font-size: 13px; }}
 @media print {{ body {{ margin: 0; }} }}
</style></head><body>
<h1>{e(c['name'])}</h1><p class=note>Monthly video report · {month_name} · {e(p['name'])} plan</p>
<div class=stats><div><b>{total_s} / {goal_s}</b>Shorts this month</div>
<div><b>{total_l} / {goal_l}</b>5-minute videos</div>
<div><b>{'Posted for you' if c.get('delivery') == 'youtube' else 'Sent to you'}</b>{'on your YouTube channel' if c.get('delivery') == 'youtube' else 'ready to post (with captions)'}</div></div>
{''.join(blocks)}
<footer>Next month: {goal_s} Shorts{f' and {goal_l} five-minute videos' if goal_l else ''}, written in your niche and shaped by what performed best this month.
Reply with any topics, offers or festivals you want covered.</footer>
</body></html>"""


def write(client_id, month=None):
    month = month or dt.date.today().strftime("%Y-%m")
    c = clients.get(client_id)
    out = os.path.join(ROOT, "reports", c["id"])
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{month}.html")
    open(path, "w").write(render(c, month))
    return path


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "--all":
        for c in clients.load():
            if c.get("status", "active") == "active":
                print(write(c["id"], args[1] if len(args) > 1 else None))
    else:
        print(write(args[0], args[1] if len(args) > 1 else None))
