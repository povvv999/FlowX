#!/usr/bin/env python3
"""earnings.py - views, subscribers, watch time and money, for every signed-in channel, with totals.

    .venv/bin/python earnings.py            # last 28 days + lifetime
    .venv/bin/python earnings.py --days 7

Reads every accounts/<name>/token.json. Revenue only appears once a channel is in the YouTube
Partner Program; before that it shows "not monetized" instead of a made-up zero. Each run appends a
row per channel to earnings_history.csv so you can see the trend.
"""
import csv, datetime as dt, json, os, sys

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from yt_auth import accounts, creds

ROOT = os.path.dirname(os.path.abspath(__file__))


def report(an, start, end, metrics):
    """One YouTube Analytics row, or None when YouTube has no data yet (new channels, and the last 2-3 days)."""
    r = an.reports().query(ids="channel==MINE", startDate=start, endDate=end, metrics=metrics).execute()
    rows = r.get("rows")
    return dict(zip(metrics.split(","), rows[0])) if rows else None


def uploads(yt, ch):
    """Every upload with its live view counter and publish date (the counters YouTube shows under each video)."""
    pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok or len(ids) >= 2000:
            break
    out = []
    for k in range(0, len(ids), 50):
        for v in yt.videos().list(part="statistics,snippet", id=",".join(ids[k:k + 50])).execute().get("items", []):
            out.append((v["snippet"]["publishedAt"][:10], int(v["statistics"].get("viewCount", 0))))
    return out


def channel(account, days):
    c = creds(account)
    yt = build("youtube", "v3", credentials=c)
    an = build("youtubeAnalytics", "v2", credentials=c)
    ch = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    st = ch["statistics"]
    end = dt.date.today()
    start = end - dt.timedelta(days=days)
    vids = uploads(yt, ch)
    live_total = sum(n for _, n in vids)
    live_period = sum(n for d, n in vids if d >= start.isoformat())
    out = {"account": account, "channel": ch["snippet"]["title"], "subs": int(st.get("subscriberCount", 0)),
           "videos": len(vids) or int(st.get("videoCount", 0)),
           "lifetime_views": max(live_total, int(st.get("viewCount", 0)))}
    base = report(an, start.isoformat(), end.isoformat(), "views,estimatedMinutesWatched,subscribersGained")
    # Analytics runs 2-3 days behind and is empty for brand-new channels. Then the views come from the live
    # counters of the videos posted in this period, and watch time is unknown rather than zero.
    if base and not any(float(v) for v in base.values()) and live_period:
        base = None   # all zeros while the videos clearly have views = YouTube hasn't processed it yet
    out["analytics"] = base is not None
    a_views = int(base["views"]) if base else 0
    out["views"] = max(a_views, live_period)
    out["views_live"] = live_period > a_views
    out["watch_hours"] = round(base["estimatedMinutesWatched"] / 60, 1) if base else None
    out["subs_gained"] = int(base["subscribersGained"]) if base else None
    out["revenue"] = out["revenue_lifetime"] = None   # None = not in the Partner Program / no money data
    try:
        m = report(an, start.isoformat(), end.isoformat(), "estimatedRevenue")
        life = report(an, "2005-01-01", end.isoformat(), "estimatedRevenue")
        if m is not None and base is not None:
            out["revenue"] = round(float(m["estimatedRevenue"]), 2)
        if life is not None and (base is not None or float(life["estimatedRevenue"])):
            out["revenue_lifetime"] = round(float(life["estimatedRevenue"]), 2)
    except HttpError:
        pass
    return out


def money(v):
    return "not monetized" if v is None else f"${v:,.2f}"


def collect(days=28):
    """Stats for every signed-in channel. Returns (rows, errors)."""
    rows, errors = [], []
    for a in accounts():
        try:
            rows.append(channel(a, days))
        except Exception as e:  # one broken channel should not hide the others
            errors.append(f"{a}: {e}")
    return rows, errors


def main():
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 28
    if not accounts():
        sys.exit("no channels signed in yet - run: .venv/bin/python yt_auth.py main")
    rows, errors = collect(days)
    for e in errors:
        print(f"  error - {e}")
    print(f"\n  last {days} days\n")
    print(f"  {'channel':<24}{'subs':>8}{'+subs':>7}{'views':>10}{'watch h':>9}{'revenue':>16}{'lifetime $':>16}")
    for r in rows:
        print(f"  {r['channel'][:23]:<24}{r['subs']:>8,}{(r['subs_gained'] or 0):>7,}{r['views']:>10,}{(r['watch_hours'] if r['watch_hours'] is not None else '-'):>9}"
              f"{money(r['revenue']):>16}{money(r['revenue_lifetime']):>16}")
    paid = [r for r in rows if r["revenue"] is not None]
    print(f"  {'TOTAL':<24}{sum(r['subs'] for r in rows):>8,}{sum(r['subs_gained'] or 0 for r in rows):>7,}"
          f"{sum(r['views'] for r in rows):>10,}{round(sum(r['watch_hours'] or 0 for r in rows), 1):>9}"
          f"{money(sum(r['revenue'] for r in paid) if paid else None):>16}"
          f"{money(sum(r['revenue_lifetime'] for r in paid) if paid else None):>16}\n")
    hist = os.path.join(ROOT, "earnings_history.csv")
    new = not os.path.exists(hist)
    with open(hist, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "days"] + list(rows[0].keys()) if rows else ["date"])
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({"date": dt.date.today().isoformat(), "days": days, **r})


if __name__ == "__main__":
    main()
