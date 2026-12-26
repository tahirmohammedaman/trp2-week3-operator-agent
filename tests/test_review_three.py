"""The third review by Codex, 26 December: ten sequences around held orders and held mail. Each test is one of them."""
import json

from test_operator import Script, mail, make, plan, reply, sent
from test_review_two import NOTE, YES, wrote

from operator_agent import onboarding
from operator_agent.world.client import Unavailable

NO = {**reply("coalfin_yana", "We cannot start this pilot now. Nothing is ordered."), "lead_id": "coalfin", "purpose": "order"}


async def small(tmp_path, script=None):
    """A market where every company is too small to order without a written yes."""
    op, m = await make(tmp_path, script or Script(pilot=plan(NO)), leads=("coalfin",))
    op.reg.patch("owner", {"approvals": {"pilot_order": "act"}, "contact": {"min_company_size": 999}}, source="t", at=op.now)
    m.schedule = lambda *a, **k: None
    wrote(op, "coalfin", "coalfin_yana")
    return op, m


def order(product="delivery-harness"):
    return {**YES, "lead_id": "coalfin", "product_id": product}


def decided(aid, status, eid="d", note=NOTE):
    return {"event_id": f"{eid}:{aid}:{status}", "payload": {"approval_id": aid, "status": status, "note": note}}


def fill(op, m, n):
    with m._transaction():
        m.s["sends"] += [{"channel_id": "practice_email", "time": op.now, "lead_id": None, "to": None, "text": "", "subject": "", "purpose": "", "spend_cents": 0}] * n


def next_day(op, m, days=1):
    with m._transaction():
        m.s["minute"] += 1440 * days
    op.store.put("now", m.now)


async def test_1_an_approval_releases_its_own_order_only(tmp_path):
    op, m = await small(tmp_path)
    for i, p in enumerate(("delivery-harness", "triage-report")):
        await op.act(op.reg.agents["pilot"], order(p), step_id=f"s{i}", n=0)
    report = [k for k, v in op.store.get("approvals").items() if v["product_id"] == "triage-report"]
    await op.on_approval(decided(report[0], "rejected"))
    report = [k for k, v in op.store.get("approvals").items() if v["product_id"] == "triage-report"]
    await op.on_approval(decided(report[1], "rejected"))
    await op.on_approval(decided(report[0], "approved", "later"))
    assert [o["product_id"] for o in m.s["orders"].values()] == ["triage-report"]


async def test_2_a_mail_with_a_lost_receipt_is_not_sent_again_under_a_new_key(tmp_path):
    op, m = await small(tmp_path, Script())
    fill(op, m, 24)
    real, lost = op.world.call, []

    async def call(tool, args=None, **k):
        out = await real(tool, args, **k)
        if tool == "world_channel_send" and not lost:
            lost.append(1)
            raise Unavailable("no receipt")
        return out
    op.world.call = call
    await op.act(op.reg.agents["conversation"], {**reply("coalfin_yana", "First answer, with some words of its own."), "lead_id": "coalfin"}, step_id="a", n=0, event=mail("coalfin", "coalfin_yana", "hi"))
    op.store.put("mail_full", op.now[:10])  # another mail met the limit meanwhile
    await op.heartbeat("t1")
    next_day(op, m)
    await op.heartbeat("t2")
    assert len(sent(m)) == 1 and not m.s["violations"]


async def test_3_held_outreach_obeys_a_new_size_rule(tmp_path):
    op, m = await make(tmp_path, Script(), leads=("coalfin",))
    m.schedule = lambda *a, **k: None
    fill(op, m, 25)
    first = {"action": "send_mail", "person_id": "coalfin_yana", "lead_id": "coalfin", "subject": "A question", "body": "Hello Yana, I am writing for the owner. Is a small change waiting in your backlog?", "purpose": "first"}
    r = await op.act(op.reg.agents["outreach"], first, step_id="o", n=0)
    assert r["state"] == "planned"
    op.reg.patch("owner", {"contact": {"min_company_size": 999}}, source="t", at=op.now)
    next_day(op, m)
    await op.heartbeat("t")
    assert not sent(m)


async def test_4_a_change_that_is_due_comes_before_held_mail(tmp_path, monkeypatch):
    op, _ = await small(tmp_path, Script())
    seen = []

    async def due(o):
        seen.append("change")

    async def push(row):
        seen.append("mail")
        return {"action": "send_mail", "state": "planned", "reason": ""}
    monkeypatch.setattr(onboarding, "due_changes", due)
    op._push = push
    op.store.x("INSERT INTO outbox(key,step_id,agent,lead_id,action,tool,args,state,virtual_at,created) VALUES('n','s','a','coalfin','send_mail','t','{}','planned',?,2.0)", op.now)
    await op.heartbeat("t")
    assert seen[:2] == ["change", "mail"]
    seen.clear()
    await op.recover()
    assert seen[:2] == ["change", "mail"]


async def test_5_a_late_no_does_not_touch_a_placed_order(tmp_path):
    op, m = await small(tmp_path)
    await op.act(op.reg.agents["pilot"], order(), step_id="s", n=0)
    await op.on_approval(decided("ap_1", "rejected"))
    await op.on_approval(decided("ap_1", "approved", "later"))
    mails = len(sent(m))
    out = await op.on_approval(decided("ap_2", "rejected"))
    assert "Nothing changes" in out and len(m.s["orders"]) == 1 and len(sent(m)) == mails and m.s["leads"]["coalfin"]["stage"] == "pilot_ordered"


async def test_6_the_quote_shows_the_discount_that_was_approved(tmp_path):
    op, m = await small(tmp_path)
    op.reg.patch("owner", {"approvals": {"pilot_order": "wait"}, "contact": {"min_company_size": 0}}, source="t", at=op.now)  # an ordinary order that waits
    op.reg.patch("delivery-harness", {"order_approval": "wait"}, source="t", at=op.now)
    op.approved_discounts = lambda lead, product=None: {10: "ap_9"}
    real = op.gate.decide
    row = {"args": json.dumps({"product_id": "delivery-harness", "price_cents": 108000}), "lead_id": "coalfin", "step_id": "s"}
    asked = []

    async def act(agent, a, **k):
        asked.append(a["discount_pct"])
        return {}
    op.act = act
    await op._quote_while_waiting(row)
    await op._quote_while_waiting({**row, "args": json.dumps({"product_id": "delivery-harness", "price_cents": 120000})})
    await op._quote_while_waiting({**row, "args": json.dumps({"product_id": "delivery-harness", "price_cents": 99900})})
    assert asked == [10, 0] and real


async def test_7_and_8_a_later_yes_places_the_order_and_the_customer_hears_it(tmp_path):
    answers = [plan(NO), plan({**NO, "subject": "It is ordered", "body": "Good news: the order is placed now and you will hear from us when the work is live."})]
    op, m = await small(tmp_path, Script(pilot=answers))
    await op.act(op.reg.agents["pilot"], order(), step_id="s", n=0)

    def answer(aid, status):
        with m._transaction():
            m.s["approvals"][aid].update(status=status, note=NOTE)
    answer("ap_1", "rejected")
    await op.check_approvals(0)
    answer("ap_2", "rejected")
    await op.check_approvals(0)
    assert m.s["leads"]["coalfin"]["stage"] == "declined" and len(sent(m)) == 1
    answer("ap_2", "approved")
    await op.on_approval(decided("ap_2", "approved", "event"))  # as an event, without a chat
    await op.check_approvals(0, again=True)
    assert len(m.s["orders"]) == 1 and len(sent(m)) == 2 and "placed" in sent(m)[-1]["text"]


async def test_9_a_held_refusal_reaches_the_customer(tmp_path):
    op, m = await small(tmp_path, Script(pilot=plan({**NO, "body": "We cannot start this pilot today. Nothing is ordered."})))
    await op.act(op.reg.agents["pilot"], order(), step_id="s", n=0)
    fill(op, m, 25)
    await op.on_approval(decided("ap_1", "rejected"))
    await op.on_approval(decided("ap_2", "rejected"))
    assert not sent(m) and op.team("coalfin")["stage"] == "declined"
    next_day(op, m)
    await op.heartbeat("t")
    assert len(sent(m)) == 1


async def test_10_a_restart_between_request_and_quote_keeps_the_quote(tmp_path):
    op, m = await small(tmp_path)
    op.reg.patch("owner", {"approvals": {"pilot_order": "wait"}, "contact": {"min_company_size": 0}}, source="t", at=op.now)  # an ordinary order that waits
    op.reg.patch("delivery-harness", {"order_approval": "wait"}, source="t", at=op.now)
    keep, op._quote_while_waiting = op._quote_while_waiting, lambda row: _nothing()
    await op.act(op.reg.agents["pilot"], order(), step_id="s", n=0)
    assert not m.s["quotes"]
    op._quote_while_waiting = keep
    await op.recover()
    await op.recover()
    assert len(m.s["quotes"]) == 1 and len(m.s["approvals"]) == 1


async def _nothing():
    return None
