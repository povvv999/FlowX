#!/usr/bin/env python3
"""clients.py - FlowX as a business: paying clients, their plans, and how much they have had this month.

A client is a business or creator who pays you every month. Each client owns one or more FlowX channels
(channels.json), so their videos are written in their niche and voice like any other channel. A channel
that belongs to no client is yours and has no plan limit.

Two ways a client gets their videos:
  youtube  - they connect their own YouTube channel (Channels -> Connect) and FlowX posts for them
  files    - FlowX drops each finished video + its caption in deliveries/<client>/<YYYY-MM>/ for them
             to post on Instagram, YouTube, Facebook... (point "deliveries_dir" in settings.json at a
             Google Drive folder you shared with the client and they get each video automatically)

The plan sets how many Shorts each of the client's channels gets per month; FlowX spreads them evenly
over the month, so a 30-a-month client gets about one a day instead of 30 on the first night.

    .venv/bin/python clients.py                      # the business at a glance
    .venv/bin/python clients.py add "Sharma Dental" --plan growth --channel sharma-dental --delivery files --phone 98xxxxxx
    .venv/bin/python clients.py pause sharma-dental  # stops their videos (e.g. unpaid)
    .venv/bin/python clients.py resume sharma-dental
    .venv/bin/python clients.py paid sharma-dental   # records this month's payment
"""
import argparse, calendar, datetime as dt, json, math, os, re, sys

import channels

ROOT = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(ROOT, "clients.json")

# Prices in rupees a month. Shorts and 5-minute videos are per channel, per month.
PLANS = {
    "starter": {"name": "Starter", "price": 4999,  "shorts": 30,  "long": 0, "channels": 1,
                "pitch": "1 Short a day on one channel"},
    "growth":  {"name": "Growth",  "price": 9999,  "shorts": 60,  "long": 2, "channels": 1,
                "pitch": "2 Shorts a day + 2 five-minute videos, monthly report"},
    "pro":     {"name": "Pro",     "price": 19999, "shorts": 90,  "long": 4, "channels": 2,
                "pitch": "3 Shorts a day on 2 channels/languages + 4 five-minute videos each"},
}
GOAL = 500000             # ₹5 lakh a month
COST_PER_SHORT = 8        # ₹: Claude API (Opus 5.5) for script + title retries + translations, once you move off your own plan
COST_PER_LONG = 40        # ₹: longer script
FIXED_MONTHLY = 2500      # ₹: Claude plan, domain, Drive storage, electricity (rough)


def load():
    return json.load(open(PATH)) if os.path.exists(PATH) else []


def save(cs):
    json.dump(cs, open(PATH, "w"), indent=1, ensure_ascii=False)


def get(client_id):
    for c in load():
        if c["id"] == client_id:
            return c
    raise KeyError(f"no client '{client_id}' in clients.json")


def plan_of(c):
    p = dict(PLANS.get(c.get("plan", "starter"), PLANS["starter"]))
    if c.get("price") is not None:          # a deal you agreed that differs from the list price
        p["price"] = int(c["price"])
    for k in ("shorts", "long"):
        if c.get(k) is not None:
            p[k] = int(c[k])
    return p


def client_of(cid):
    """The client who owns channel `cid`, or None when it is your own channel."""
    for c in load():
        if cid in c.get("channels", []):
            return c
    return None


def make_id(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "client"
    taken = {c["id"] for c in load()}
    cid, n = base, 2
    while cid in taken:
        cid, n = f"{base}-{n}", n + 1
    return cid


# ------------------------------------------------------------------ what a client has had this month

def _month_key(d=None):
    return (d or dt.date.today()).strftime("%Y-%m")


def _episodes_this_month(cid, long=False):
    import night
    month, out = _month_key(), []
    for f in (night.long_episodes(cid) if long else night.episodes(cid)):
        try:
            made = dt.date.fromtimestamp(os.path.getmtime(os.path.join(f, "script.json")))
        except OSError:
            continue
        if _month_key(made) == month and night._is_long(f) == long:
            out.append(f)
    return out


def shorts_this_month(cid):
    return len(_episodes_this_month(cid))


def long_this_month(cid):
    return len(_episodes_this_month(cid, long=True))


def room_today(cid):
    """How many more Shorts channel `cid` may get today under its client's plan.
    None = no plan limit (your own channel). 0 = paused, or this month's Shorts are all made."""
    c = client_of(cid)
    if c is None:
        return None
    if c.get("status", "active") != "active":
        return 0
    left = plan_of(c)["shorts"] - shorts_this_month(cid)
    if left <= 0:
        return 0
    today = dt.date.today()
    days_left = calendar.monthrange(today.year, today.month)[1] - today.day + 1
    import night
    return max(0, math.ceil(left / days_left) - night.shorts_made_today(cid))


def long_room(cid):
    c = client_of(cid)
    if c is None:
        return None
    if c.get("status", "active") != "active":
        return 0
    return max(0, plan_of(c)["long"] - long_this_month(cid))


# ------------------------------------------------------------------ money

def summary():
    cs = load()
    active = [c for c in cs if c.get("status", "active") == "active"]
    mrr = sum(plan_of(c)["price"] for c in active)
    shorts = sum(plan_of(c)["shorts"] * max(1, len(c.get("channels", []))) for c in active)
    longs = sum(plan_of(c)["long"] * max(1, len(c.get("channels", []))) for c in active)
    cost = shorts * COST_PER_SHORT + longs * COST_PER_LONG + FIXED_MONTHLY
    month = _month_key()
    unpaid = [c["name"] for c in active if month not in c.get("paid", [])]
    rows = []
    for c in cs:
        p = plan_of(c)
        chans = c.get("channels", [])
        rows.append({"id": c["id"], "name": c["name"], "plan": p["name"], "price": p["price"],
                     "status": c.get("status", "active"), "delivery": c.get("delivery", "youtube"),
                     "channels": chans, "phone": c.get("phone", ""), "email": c.get("email", ""),
                     "since": c.get("since", ""), "paid": month in c.get("paid", []),
                     "shorts_goal": p["shorts"] * max(1, len(chans)), "long_goal": p["long"] * max(1, len(chans)),
                     "shorts_made": sum(shorts_this_month(x) for x in chans),
                     "long_made": sum(long_this_month(x) for x in chans),
                     "missing": [x for x in chans if x not in {k["id"] for k in channels.load()}]})
    return {"clients": rows, "active": len(active), "mrr": mrr, "goal": GOAL, "cost": cost,
            "profit": mrr - cost, "to_goal": max(0, GOAL - mrr), "unpaid": unpaid,
            "shorts_a_month": shorts, "shorts_a_day": round(shorts / 30, 1), "plans": PLANS,
            "clients_needed": {k: math.ceil(max(0, GOAL - mrr) / p["price"]) for k, p in PLANS.items()}}


def add(name, plan="starter", channel_ids=(), delivery="youtube", phone="", email="", price=None, notes=""):
    if plan not in PLANS:
        raise ValueError(f"plan must be one of {', '.join(PLANS)}")
    if delivery not in ("youtube", "files"):
        raise ValueError("delivery must be youtube or files")
    known = {c["id"] for c in channels.load()}
    for x in channel_ids:
        if x not in known:
            raise ValueError(f"channel '{x}' is not in channels.json - add it in Channels first")
        owner = client_of(x)
        if owner:
            raise ValueError(f"channel '{x}' already belongs to {owner['name']}")
    cs = load()
    c = {"id": make_id(name), "name": name, "plan": plan, "channels": list(channel_ids), "delivery": delivery,
         "phone": phone, "email": email, "status": "active", "since": dt.date.today().isoformat(),
         "paid": [], "notes": notes}
    if price is not None:
        c["price"] = int(price)
    cs.append(c)
    save(cs)
    return c


def update(client_id, **changes):
    cs = load()
    for c in cs:
        if c["id"] == client_id:
            c.update({k: v for k, v in changes.items() if v is not None})
            save(cs)
            return c
    raise KeyError(client_id)


def mark_paid(client_id, month=None):
    c = get(client_id)
    paid = sorted(set(c.get("paid", [])) | {month or _month_key()})
    return update(client_id, paid=paid)


def remove(client_id):
    save([c for c in load() if c["id"] != client_id])


def _rs(n):
    """₹ in Indian grouping: 500000 -> ₹5,00,000"""
    s = str(int(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = head + "," + tail
    return "₹" + s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("add")
    a.add_argument("name")
    a.add_argument("--plan", default="starter", choices=list(PLANS))
    a.add_argument("--channel", action="append", default=[], help="FlowX channel id (repeat for more)")
    a.add_argument("--delivery", default="youtube", choices=["youtube", "files"])
    a.add_argument("--phone", default="")
    a.add_argument("--email", default="")
    a.add_argument("--price", type=int, help="agreed price if not the list price")
    for k in ("pause", "resume", "paid", "remove"):
        sub.add_parser(k).add_argument("client")
    sub.add_parser("list")
    args = ap.parse_args()

    if args.cmd == "add":
        c = add(args.name, args.plan, args.channel, args.delivery, args.phone, args.email, args.price)
        print(f"added {c['name']} ({c['id']}) on {plan_of(c)['name']}")
        return
    if args.cmd == "pause":
        update(args.client, status="paused"); print("paused"); return
    if args.cmd == "resume":
        update(args.client, status="active"); print("active"); return
    if args.cmd == "paid":
        mark_paid(args.client); print("marked paid for", _month_key()); return
    if args.cmd == "remove":
        remove(args.client); print("removed"); return

    s = summary()
    print(f"{s['active']} paying clients   income {_rs(s['mrr'])}/month   costs ~{_rs(s['cost'])}   "
          f"profit ~{_rs(s['profit'])}   goal {_rs(s['goal'])} ({s['mrr'] * 100 // s['goal']}%)")
    if s["to_goal"]:
        need = "  or  ".join(f"{n} more on {PLANS[k]['name']}" for k, n in s["clients_needed"].items())
        print(f"to reach {_rs(s['goal'])}: {need}")
    print(f"FlowX makes ~{s['shorts_a_day']} client Shorts a day")
    if s["unpaid"]:
        print("not paid this month:", ", ".join(s["unpaid"]))
    for r in s["clients"]:
        print(f"  {r['name']:<26} {r['plan']:<8} {_rs(r['price']):>9}  {r['status']:<7} {r['delivery']:<8} "
              f"Shorts {r['shorts_made']}/{r['shorts_goal']}  long {r['long_made']}/{r['long_goal']}"
              f"{'  PAID' if r['paid'] else ''}{'  missing channel: ' + ','.join(r['missing']) if r['missing'] else ''}")


if __name__ == "__main__":
    main()
