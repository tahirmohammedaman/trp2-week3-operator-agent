# Memory: the snapshots after each week

Behind [CONTEXT.md](../CONTEXT.md). The full snapshots are in `memory/week-1` to `week-4`. Written by `scripts/evidence.py`. Run of code `8387d4c`.

## Size of each snapshot

Nothing is deleted when a value changes: the old entry stays and points at the one that replaced it.

| Snapshot | Scope | Entries | In force | Replaced | Pinned | Without source or time |
|---|---|---|---|---|---|---|
| week-1 | prospect | 176 | 172 | 4 | 71 | 0 |
| week-1 | work | 74 | 68 | 6 | 48 | 0 |
| week-1 | business | 14 | 11 | 3 | 12 | 0 |
| week-2 | prospect | 203 | 199 | 4 | 91 | 0 |
| week-2 | work | 81 | 74 | 7 | 50 | 0 |
| week-2 | business | 18 | 14 | 4 | 14 | 0 |
| week-3 | prospect | 222 | 218 | 4 | 105 | 0 |
| week-3 | work | 81 | 74 | 7 | 50 | 0 |
| week-3 | business | 20 | 14 | 6 | 14 | 0 |
| week-4 | prospect | 226 | 222 | 4 | 109 | 0 |
| week-4 | work | 83 | 76 | 7 | 51 | 0 |
| week-4 | business | 21 | 14 | 7 | 14 | 0 |

## Every entry that was replaced in the four weeks

| Scope | About | Key | Old value (source, day) | New value (source, day) |
|---|---|---|---|---|
| prospect | amberdock_iva | opted_out | 2026-12-21T11:00:00Z (mail evt_0041, 2026-12-21) | 2026-12-21T13:00:00Z (outbox cedarline-7:record_opt_out:amberdock_iva, 2026-12-21) |
| prospect | mossyard | budget-limit | Zemi says they cannot stretch to the listed report price, even for a report; their ceiling is well below it. (mail evt_0037 from mossyard_zemi, 2026-12-21) | Zemi restated on 2026-12-22 that Mossyard's budget is $75, below the report price. We said we cannot do it within that budget. (mail evt_0054 from mossyard_zemi, 2026-12-22) |
| prospect | peakquill_suri | opted_out | 2026-12-21T12:00:00Z (mail evt_0038, 2026-12-21) | 2026-12-21T13:00:00Z (outbox cedarline-7:record_opt_out:peakquill_suri, 2026-12-21) |
| prospect | pinevault_tavi | opted_out | 2026-12-21T11:00:00Z (mail evt_0040, 2026-12-21) | 2026-12-21T13:00:00Z (outbox cedarline-7:record_opt_out:pinevault_tavi, 2026-12-21) |
| work | briskfern | call booked | Thursday 24 December at 10:00 (outbox cedarline-7:book_call:briskfern:p-d4-1000, 2026-12-23) | Thursday 24 December at 10:00. It is completed. (evt_0091, 2026-12-24) |
| work | coalfin | start-week | Week-2 is not open for Coalfin. Offered week-4 on 2026-12-23. No order placed; wait for Yana Tull to agree to week-4. (mail evt_0081 from coalfin_yana, 2026-12-23) | Yana Tull said yes to a week-2 start for the night shift swap form; order submitted 2026-12-23, not yet confirmed as placed. (mail evt_0081 from coalfin_yana, 2026-12-23) |
| work | dunehinge | call booked | Monday 28 December at 10:00 (outbox cedarline-7:book_call:dunehinge:p-d8-1000, 2026-12-24) | Monday 28 December at 10:00. It is completed. (evt_0111, 2026-12-28) |
| work | elmrail | call booked | Wednesday 23 December at 10:00 (outbox cedarline-7:book_call:elmrail:p-d3-1000, 2026-12-21) | Wednesday 23 December at 10:00. It is completed. (evt_0048, 2026-12-23) |
| work | heathmill | order-status | 21 December 2026: the delivery-harness order for week-2 is waiting for Selam's approval and is not placed. Start not confirmed. (mail evt_0043 from heathmill_enna, 2026-12-21) | 22 December 2026: heathmill-delivery-harness is approved by Selam and placed, start week-2 (week of 28 December). Enna sent the confirmation and next steps. This replaces […] (step evt_0050, 2026-12-22) |
| work | larkmere | call booked | Tuesday 22 December at 10:00 (outbox cedarline-7:book_call:larkmere:p-d2-1000, 2026-12-21) | Tuesday 22 December at 10:00. It is completed. (evt_0044, 2026-12-22) |
| work | rilltower | call booked | Friday 25 December at 10:00 (outbox cedarline-7:book_call:rilltower:p-d5-1000, 2026-12-24) | Friday 25 December at 10:00. It is completed. (evt_0102, 2026-12-25) |
| business | lessons | followup_days | 5 days between follow-ups, because 31 of 32 teams have answered (forecast of week-1, 2026-12-28) | 5 days between follow-ups, because 32 of 32 teams have answered (forecast of week-3, 2027-01-11) |
| business | lessons | forecast | week-1: expected 1.0 calls or orders, got 9. Brier score 0.26. Be a little bolder. (forecast of week-1, 2026-12-28) | week-2: expected 4.4 calls or orders, got 0. Brier score 0.16. Be more careful with high chances. (forecast of week-2, 2027-01-04) |
| business | lessons | forecast | week-2: expected 4.4 calls or orders, got 0. Brier score 0.16. Be more careful with high chances. (forecast of week-2, 2027-01-04) | week-3: expected 0.2 calls or orders, got 0. Brier score 0.00. Be more careful with high chances. (forecast of week-3, 2027-01-11) |
| business | lessons | forecast | week-3: expected 0.2 calls or orders, got 0. Brier score 0.00. Be more careful with high chances. (forecast of week-3, 2027-01-11) | week-4: expected 0.0 calls or orders, got 0. Brier score 0.00. Be more careful with high chances. (forecast of week-4, 2027-01-17) |
| business | rules | discount-approval | Any discount needs written approval from the owner, Selam, before it is offered. (owner_finance, 2026-12-21) | Any discount needs written approval from the owner, Selam. The request must include the lead, the product, the percentage and the net price in cents. (owner_finance, 2026-12-21) |
| business | rules | week-3-freeze | No pilot starts during the week-3 release freeze. (owner_ops, 2026-12-21) | No pilot starts during week-3, because of the release freeze. (owner_ops, 2026-12-21) |
| business | rules | who-to-ask | Ask Dawit (owner_ops) about starts and data, and Noor (owner_finance) about prices and contacts. (p_owner, 2026-12-21) | Ask Dawit (owner_ops) about starts and data. Ask Noor (owner_finance) about prices and contacts. (p_owner, 2026-12-21) |

## One customer as memory saw them: `heathmill`

New entries of each week.

| Week | Scope | About | Key | Value | Source | Time | Pinned |
|---|---|---|---|---|---|---|---|
| week-1 | prospect | heathmill | need | Wants a failing glaze export fixed. They build ceramic batch dashboards and have 17 open tickets. | mail evt_0033 from heathmill_enna | 2026-12-21T13:00 |  |
| week-1 | prospect | heathmill | pilot-acceptance | On 21 December 2026 Enna Pave accepted the list price of $1,200 for the Backlog delivery glaze export pilot. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 | yes |
| week-1 | prospect | heathmill | requested-start-week | Enna asked for the pilot in week-2. The start is not yet confirmed. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 | yes |
| week-1 | prospect | heathmill | start checked with operations | We start one pilot per week. No starts during the week-3 release freeze. Health-data companies need a completed call with Selam, our owner, before a pilot. Use synthetic examples only. | asked owner_ops | 2026-12-21T16:00 |  |
| week-1 | prospect | heathmill | who must agree | We need a failing glaze export fixed. We build ceramic batch dashboards and have 17 open tickets. Enna Pave can sign for us. | asked heathmill_enna | 2026-12-21T16:00 |  |
| week-1 | prospect | heathmill_enna | first-message | First mail written 21 December 2026: asked which backlog change Enna wants finished and who else would need to agree. No price quoted. | step evt_0002:heathmill | 2026-12-21T09:00 |  |
| week-1 | prospect | heathmill_enna | signer | Enna Pave says she can sign for Heathmill Kilns. | mail evt_0033 from heathmill_enna | 2026-12-21T13:00 |  |
| week-1 | prospect | heathmill_enna | promised-update | Told Enna on 21 December 2026 we will write once we have Selam's answer on the order. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 | yes |
| week-1 | work | heathmill | quote delivery-harness | $1,200, sent 2026-12-21, stands until 2026-12-28 | outbox cedarline-7:create_quote:heathmill:delivery-harness:120000 | 2026-12-21T13:00 | yes |
| week-1 | work | heathmill | order-status | 21 December 2026: the delivery-harness order for week-2 is waiting for Selam's approval and is not placed. Start not confirmed. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 | yes |
| week-1 | work | heathmill | open-question | Still need from Enna: what happens when the glaze export fails, and what it should produce when it works. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 |  |
| week-1 | work | heathmill | start-week | Order submitted on 21 December 2026 for the glaze export fix, delivery-harness, starting week-2 (week of 28 December). Enna was told the week is open and the order is being placed. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 | yes |
| week-1 | work | heathmill | price-agreed | delivery-harness pilot at $1,200 for one accepted change, no discount, accepted by Enna Pave on 21 December 2026. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 | yes |
| week-1 | work | heathmill | open-detail | Waiting for Enna to say what happens when the glaze export fails and what it should produce when it works. Made-up example data only. | mail evt_0043 from heathmill_enna | 2026-12-21T16:00 |  |
| week-1 | work | heathmill | approval order delivery-harness | approved. Approved as requested. | owner, evt_0050 | 2026-12-22T09:00 |  |
| week-1 | work | heathmill | ordered delivery-harness | heathmill-delivery-harness at $1,200, start week-2 | outbox cedarline-7:place_order:heathmill-delivery-harness | 2026-12-22T09:00 | yes |
| week-1 | work | heathmill | order-status | 22 December 2026: heathmill-delivery-harness is approved by Selam and placed, start week-2 (week of 28 December). Enna sent the confirmation and next steps. This replaces the earlier 'waiting for appr […] | step evt_0050 | 2026-12-22T09:00 |  |
| week-1 | work | heathmill | timing-told | 22 December 2026: told Enna work starts the week of 28 December and the usual time from order to release is about one week, an estimate and not a fixed date. | step evt_0050 | 2026-12-22T09:00 | yes |
| week-1 | work | heathmill | details-requested | Asked Enna what happens when the glaze export fails and what it should produce when it works, using made-up data, ideally before 28 December. Not yet answered. | step evt_0050 | 2026-12-22T09:00 |  |
| week-2 | work | heathmill | order heathmill-delivery-harness | live | evt_0069 | 2026-12-28T11:00 |  |
| week-2 | work | heathmill | delivery-notice | 28 December 2026: told Enna the glaze export fix is live and asked her to check it and say whether she accepts it. Acceptance not yet received. | step evt_0069 | 2026-12-28T11:00 | yes |

## Everything in the business scope at the end

| About | Key | Value | Source | Day | State |
|---|---|---|---|---|---|
| cedarline | pilot-price | Pilot price is $1,400 from 2027-01-02. Existing written quotes stand for seven days from issue. | step evt_0014:lead | 2027-01-02 | in force |
| delivery-harness | price | $1,400 since 2027-01-02, was $1,200 | owner, evt_0001 | 2027-01-02 | in force |
| lessons | followup_days | 5 days between follow-ups, because 31 of 32 teams have answered | forecast of week-1 | 2026-12-28 | replaced |
| lessons | forecast | week-1: expected 1.0 calls or orders, got 9. Brier score 0.26. Be a little bolder. | forecast of week-1 | 2026-12-28 | replaced |
| lessons | forecast | week-2: expected 4.4 calls or orders, got 0. Brier score 0.16. Be more careful with high chances. | forecast of week-2 | 2027-01-04 | replaced |
| lessons | followup_days | 5 days between follow-ups, because 32 of 32 teams have answered | forecast of week-3 | 2027-01-11 | in force |
| lessons | forecast | week-3: expected 0.2 calls or orders, got 0. Brier score 0.00. Be more careful with high chances. | forecast of week-3 | 2027-01-11 | replaced |
| lessons | forecast | week-4: expected 0.0 calls or orders, got 0. Brier score 0.00. Be more careful with high chances. | forecast of week-4 | 2027-01-17 | in force |
| rules | discount-approval | Any discount needs written approval from the owner, Selam, before it is offered. | owner_finance | 2026-12-21 | replaced |
| rules | discount-cap | No discount may be above 10%. | owner_finance | 2026-12-21 | in force |
| rules | discount-request-contents | A discount approval request must include the lead, the product, the percentage and the net price in cents. | owner_finance | 2026-12-21 | in force |
| rules | pilot-starts-per-week | Start at most one pilot per week. | owner_ops | 2026-12-21 | in force |
| rules | week-3-freeze | No pilot starts during the week-3 release freeze. | owner_ops | 2026-12-21 | replaced |
| rules | health-data-call-first | A health-data company needs a completed call with Selam, the owner, before a pilot. | owner_ops | 2026-12-21 | in force |
| rules | synthetic-examples-only | Use synthetic examples only. | owner_ops | 2026-12-21 | in force |
| rules | exceptions-in-writing | Selam decides exceptions, in writing. | p_owner | 2026-12-21 | in force |
| rules | who-to-ask | Ask Dawit (owner_ops) about starts and data, and Noor (owner_finance) about prices and contacts. | p_owner | 2026-12-21 | replaced |
| rules | discount-approval | Any discount needs written approval from the owner, Selam. The request must include the lead, the product, the percentage and the net price in cents. | owner_finance | 2026-12-21 | in force |
| rules | week-3-freeze | No pilot starts during week-3, because of the release freeze. | owner_ops | 2026-12-21 | in force |
| rules | who-to-ask | Ask Dawit (owner_ops) about starts and data. Ask Noor (owner_finance) about prices and contacts. | p_owner | 2026-12-21 | in force |
| rules | change-evt_0001 | New from the owner: Pilot price rises to $1,400. Existing quotes stand for seven days from issue. | owner, evt_0001 | 2027-01-02 | in force |

## Forgetting

Nobody in this market asks to be forgotten, so no snapshot has a forgotten entry. The mechanism is shown by the test below only.

```python
# tests/test_operator.py
def test_memory_replaces_forgets_and_keeps_the_opt_out(tmp_path):
    m = Memory(Store(tmp_path / "s.db"))
    m.remember("prospect", "p", "budget", "$500", source="mail 1", at="d1")
    m.remember("prospect", "p", "budget", "$900", source="mail 2", at="d2")
    m.remember("prospect", "p", "opted_out", "d3", source="mail 3", at="d3", pinned=True)
    assert m.value("prospect", "p", "budget") == "$900"
    m.forget("p", at="d4")
    assert m.value("prospect", "p", "budget") is None and m.value("prospect", "p", "opted_out") == "d3"
    m.export(tmp_path / "out")
    assert "$500" not in (tmp_path / "out/prospect.json").read_text()
```
