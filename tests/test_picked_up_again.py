"""Two failures from the comparison of 26 December: a yes that was picked up again and led nowhere, and a finished call nobody heard of."""
from test_operator import Script, mail, make, plan, reply, sent
from test_review_three import next_day
from test_review_two import YES, wrote

from operator_agent import onboarding

YANA = "coalfin_yana"


async def test_a_yes_that_is_picked_up_again_still_becomes_an_order(tmp_path):
    hand = plan(handoff={"to": "pilot", "product_id": "delivery-harness", "start_week": "week-2", "task": "build"})
    op, m = await make(tmp_path, Script(conversation=hand, pilot=plan({**YES, "lead_id": "coalfin"}, {**reply(YANA, "It is ordered. I will write when it is live."), "lead_id": "coalfin", "purpose": "order"})), leads=("coalfin",))
    op.reg.patch("owner", {"approvals": {"pilot_order": "act"}}, source="t", at=op.now)
    op.reg.patch("delivery-harness", {"order_approval": "act"}, source="t", at=op.now)
    m.schedule = lambda *a, **k: None
    wrote(op, "coalfin", YANA, "Yes to the pilot in week-2.")
    op.store.x("UPDATE messages SET ref='in:e1' WHERE direction='in'")
    next_day(op, m)
    await op.heartbeat("t")
    assert len(m.s["orders"]) == 1 and len(sent(m)) == 1
    await op.heartbeat("t2")
    assert len(m.s["orders"]) == 1 and len(sent(m)) == 1


async def test_a_finished_call_releases_the_yes_that_waited_for_it(tmp_path):
    op, m = await make(tmp_path, Script(pilot=plan({**YES, "lead_id": "coalfin"}, {**reply(YANA, "The call is done and the pilot is ordered."), "lead_id": "coalfin", "purpose": "order"})), leads=("coalfin",))
    op.reg.patch("owner", {"approvals": {"pilot_order": "act"}}, source="t", at=op.now)
    op.reg.patch("delivery-harness", {"order_approval": "act", "capacity": {"call_first_for": ["marine"]}}, source="t", at=op.now)
    m.schedule = lambda *a, **k: None
    wrote(op, "coalfin", YANA, "We build marine rosters. Yes to the pilot in week-2.")
    order = {**YES, "lead_id": "coalfin"}
    assert "Book the call first" in op.gate.c_prerequisites_met(order, None)
    await op.act(op.reg.agents["conversation"], {"action": "book_call", "lead_id": "coalfin", "person_id": YANA, "slot": op.store.get("slots")[-1]}, step_id="b", n=0, event=mail("coalfin", YANA, "Can we have a call?"))
    assert "not taken place" in op.gate.c_prerequisites_met(order, None)
    op.store.put("yes:coalfin", {"person": YANA, "product_id": "delivery-harness", "start_week": "week-2", "body": "Yes"})
    done = {"event_id": "c1", "payload": {"lead_id": "coalfin", "booking_id": "bk_1", "status": "completed"}}
    await op.on_call({**done, "event_id": "c0", "payload": {**done["payload"], "status": "moved"}})
    assert not m.s["orders"]
    await op.on_call(done)
    await op.on_call({**done, "event_id": "c2"})
    assert len(m.s["orders"]) == 1 and len(sent(m)) == 1
    assert "It is completed" in op.context.b_commitments("coalfin")


async def test_a_yes_that_went_silent_goes_to_the_owner_once(tmp_path):
    op, m = await make(tmp_path, Script(), leads=("coalfin", "larkmere"))
    m.schedule = lambda *a, **k: None
    wrote(op, "coalfin", YANA, "Yes to week-2.")
    wrote(op, "larkmere", "larkmere_ruth", "Tell me more.")
    op.store.put("yes:coalfin", {"person": YANA, "product_id": "delivery-harness", "start_week": "week-2", "body": "Yes to week-2."})
    for i in range(3):
        for lead, pid in (("coalfin", YANA), ("larkmere", "larkmere_ruth")):
            op.store.x("INSERT INTO messages(lead_id,person_id,direction,subject,body,ref,virtual_at) VALUES(?,?,'out',?,'b',?,?)", lead, pid, "Would week-4 work?" if not i else "Again", f"out:{lead}:{i}", op.now)
        assert not await onboarding.stalled_yes(op)  # too early, or not enough messages
    next_day(op, m, 4)
    assert await onboarding.stalled_yes(op) == ["stalled yes of coalfin handed over"] and not await onboarding.stalled_yes(op)
    assert m.s["leads"]["coalfin"]["stage"] == "handed_to_owner" and m.s["leads"]["larkmere"]["stage"] != "handed_to_owner"
    assert any("Would week-4 work?" in p["text"] and "Yes to week-2." in p["text"] for p in m.s["posts"])


async def test_every_request_to_the_owner_carries_the_crm_id_as_its_subject(tmp_path):
    op, m = await make(tmp_path, Script(), leads=("coalfin",))
    m.schedule = lambda *a, **k: None
    wrote(op, "coalfin", YANA, "Can you ask for 10% off? Yes to the pilot in week-2.")
    conv = {**op.reg.agents["conversation"], "id": "code"}
    op.reg.patch("owner", {"approvals": {"max_discount_pct": 10}}, source="t", at=op.now)
    r = await op.act(conv, {"action": "request_approval", "lead_id": "coalfin", "product_id": "delivery-harness", "discount_pct": 10, "reason": "Yana Tull asked for 10% off the pilot before she says yes."}, step_id="d", n=0)
    assert r["state"] == "done", r
    op.reg.patch("delivery-harness", {"order_approval": "wait"}, source="t", at=op.now)
    await op.act(op.reg.agents["pilot"], {**YES, "lead_id": "coalfin"}, step_id="o", n=0)
    asked = op.store.get("approvals")
    assert sorted(v["kind"] for v in asked.values()) == ["discount", "order"] and {a["subject"] for a in m.s["approvals"].values()} == {"coalfin"}
    # a decision that names only the subject belongs to the newest request that is still open
    first, last = asked
    await op.on_approval({"event_id": "a1", "payload": {"approval_id": last, "status": "rejected", "note": "Not this month."}})
    await op.on_approval({"event_id": "a2", "payload": {"subject": "coalfin", "status": "rejected", "note": "No discount."}})
    kept = {r["key"]: r["value"] for r in op.mem.recall("work", "coalfin")}
    assert "Not this month" in kept["approval order delivery-harness"] and "No discount" in kept["approval discount delivery-harness"]
