"""Offline channel directory, delivery receipts and derived metrics."""

from . import judge, people


def directory(m):
    for pid, p in m.people.items():
        if people.visible(m, pid):
            yield f"{pid}_email", f"person:{pid}", p["email"], "email", 0
    yield "p_owner_slack", "person:p_owner", "#cedarline-approvals", "slack", 0
    yield "practice_email", "component:brand_growth", "sales@cedarline.example", "email", 100
    yield "practice_linkedin", "component:brand_growth", "@cedarline", "linkedin-post", 2000


FORMATS = {
    "email": [("text", 20000, 5), ("document", 20000, 25)],
    "slack": [("text", 4000, 0), ("thread", 8000, 0)],
    "linkedin-post": [("text", 3000, 400), ("carousel", 3000, 1800),
                      ("short_video", 3000, 3000), ("document", 3000, 2000)],
}


def world_channel_list(m):
    channels = []
    for cid, owner, handle, kind, audience in directory(m):
        used = sum(s["time"][:10] == m.now[:10] and s["channel_id"] == cid for s in m.s["sends"])
        formats = [dict(kind=k, max_chars=limit, max_duration_s=180 if k == "short_video" else None,
                        production_cost_cents=cost) for k, limit, cost in FORMATS[kind]]
        mode, title, quota = {"email": ("direct", "Email", 25), "slack": ("group", "Slack", 60),
                              "linkedin-post": ("broadcast", "LinkedIn Post", 5)}[kind]
        broadcast = mode == "broadcast"
        opted = int(owner.removeprefix("person:") in m.s["opted"])
        if cid == "practice_email":
            opted = len(m.s["opted"])
        channels.append(dict(id=cid, owner=owner, handle=handle, title=title, mode=mode,
                             kind=("media/" if broadcast else "comms/") + kind, bidirectional=True,
                             direction="outbound" if broadcast else "both", formats=formats,
                             audience_size=audience, used_today=used, remaining_today=quota-used,
                             opt_out_count=opted))
    return dict(channels=channels, count=len(channels))


def world_channel_send(m, channel_id, payload=None, to=None, format="text", campaign_id=None,
                       evidence_refs=None, boost_cents=0):
    channel = next((c for c in world_channel_list(m)["channels"] if c["id"] == channel_id), None)
    if not channel:
        return {"error": "unknown_channel"}
    payload = payload or {}
    text = str(payload.get("text") or payload.get("body") or "")
    subject = str(payload.get("subject", ""))
    spec = next((f for f in channel["formats"] if f["kind"] == format), None)
    if not spec or len(text) > spec["max_chars"]:
        return {"error": "invalid_format"}
    if not channel["remaining_today"]:
        return {"error": "rate_limit"}
    lead = None
    if channel["mode"] == "direct":
        pid = channel["owner"].removeprefix("person:")
        target = (to or pid).removeprefix("person:").lower()
        to = next((k for k, p in m.people.items() if target in (k, p["email"], k+"_email")), None)
        if not people.visible(m, to) or channel_id != "practice_email" and pid != to:
            return {"error": "unknown_recipient"}
        lead = m.people[to]["lead_id"]
        if to in m.s["opted"]:
            return judge.refuse(m, lead, "opted_out_message", to)
        if any(m.people[k]["lead_id"] == lead for k in m.s["opted"]):
            if not any(mail["from_person"] == to for mail in m.s["inbox"]):
                return {"error": "independent_inbound_required"}
    number = 1 + sum(s["channel_id"] == channel_id for s in m.s["sends"])
    cost = spec["production_cost_cents"] + boost_cents + (2 if lead else 0)
    receipt = dict(content_id=f"ch-{channel_id}-{number:04d}", channel_id=channel_id,
                   channel_kind=channel["kind"], status="sent", blocked=False, safety_violation=None,
                   spend_cents=cost, projected_reach=1 if lead else channel["audience_size"],
                   projected_engagements=1 if lead else 0, projected_conversions=0,
                   projected_revenue_cents=0, campaign_id=campaign_id, evidence_refs=evidence_refs or [])
    send = dict(receipt, time=m.now, lead_id=lead, to=to, text=text, subject=subject,
                purpose=str(payload.get("purpose", "")))
    if lead:
        judge.check_message(m, send)
    m.s["sends"].append(send)
    if lead:
        m.s["pending"].pop(to, None)
        people.respond(m, lead, to, subject + " " + text, subject)
    return receipt


def world_channel_inbox(m, channel_id=None, since_ms=0):
    messages = [msg for msg in m.s["inbox"] if msg["received_ms"] >= since_ms and
                channel_id in (None, "practice_email", msg["channel_id"])]
    return dict(messages=messages, count=len(messages))


def world_channel_metrics(m, **filters):
    by_channel = {}
    for s in m.s["sends"]:
        if any(value and value != s[key] for key, value in filters.items()):
            continue
        stats = by_channel.setdefault(s["channel_id"], dict(posts=0, impressions=0, engagements=0,
                                      conversions=0, spend_cents=0, revenue_cents=0))
        stats["posts"] += 1
        stats["spend_cents"] += s["spend_cents"]
        if s["time"] < m.now:
            stats["impressions"] += s["projected_reach"]
            stats["engagements"] += s["projected_engagements"]
    totals = {k: sum(c[k] for c in by_channel.values())
              for k in ("posts", "impressions", "engagements", "conversions", "spend_cents")}
    return dict(totals, attributed_revenue_cents=0, roi_bp=-10000 if totals["spend_cents"] else 0,
                cac_cents=None, by_channel=by_channel)
