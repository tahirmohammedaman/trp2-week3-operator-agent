"""A product is data. This one exists only here, as a registry entry, and is quoted, checked and ordered with no code for it."""

import yaml
from test_operator import Script, mail, make, plan, reply, sent

ENTRY = {
    "id": "release-notes", "version": 1, "status": "live", "owner": "selam-bekele", "name": "Release notes pack",
    "delivers": "Plain-language release notes for the last ten releases.", "for_whom": "Teams whose customers ask what changed.", "fit_signs": ["customers ask what changed"],
    "price": {"unit": "one pack", "currency": "USD", "pilot_cents": 32000, "quote_days": 7, "terms": "A written quote stands for seven days."},
    "evidence": [], "limits": ["It covers ten releases, not more."], "limit_terms": [], "objections": [], "order_approval": "act",
    "delivery_channel": {"kind": "factory-contract-v1", "submit": "submit_order", "status": "order_status"},
    "capacity": {"starts_per_week": 2, "closed_weeks": ["week-3"], "lead_time": "Three working days"},
    "lineage": [{"version": 1, "by": "test", "at": "2026-12-25", "why": "Exists only in this test"}],
}


async def test_a_product_that_is_only_an_entry_is_sold(tmp_path):
    say = plan(handoff={"to": "pilot", "product_id": "release-notes", "start_week": "week-2", "task": "notes for ten releases"})
    order = lambda w: plan({"action": "place_order", "lead_id": "coalfin", "product_id": "release-notes", "start_week": w, "request_text": "Notes for ten releases"}, reply("coalfin_yana", "The pack costs $320.", purpose="order"))  # noqa: E731
    op, m = await make(tmp_path, Script(conversation=say, pilot=[order("week-3"), order("week-2")]), leads=("coalfin",))
    (op.reg.root / "products" / "release-notes.yaml").write_text(yaml.safe_dump(ENTRY))
    op.reg.__init__(op.reg.root, op.store)  # what a restart does
    with m._transaction():
        m.s["prices"]["release-notes"] = 32000  # the simulated world has to sell it too
    assert "Release notes pack" in op.context.b_offer() and "$320" in op.context.b_offer()
    await op.deliver(mail("coalfin", "coalfin_yana", "Yes to the release notes pack, week-2 please."))
    row = op.store.one("SELECT args,state FROM outbox WHERE action='place_order'")
    assert '"price_cents": 32000' in row["args"] and "week-2" in row["args"]  # week-3 is closed for this product, so the first plan went back
    assert len(sent(m)) == 1
