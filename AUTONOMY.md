# Autonomy

Shown in [evidence/6-control.md](evidence/6-control.md): each tier with its trace, every refusal, every approval from question to order, the opt-outs, and both injected instructions with our answers.

What the operator may do alone, and what it may not. The tiers are data in `registry/policy.yaml`. The gate in `src/operator_agent/policy.py` enforces them, and no agent can talk its way past it. The examples are steps from the four-week run: open the trace file in `traces/week/` and search for the step.

<!-- autonomy-rows -->
| It may | Tier | Because | Counted in the four weeks | Example |
|---|---|---|---|---|
| send mail | alone | A reply in minutes keeps a deal alive and every risk in a mail is one code can check | 142 went, 15 refused | `2026-12-21.jsonl`, `evt_0002:tallow` |
| publish post | alone | Public claims carry evidence ids | 4 went | `2026-12-21.jsonl`, `evt_0002:post` |
| record opt out | alone | Waiting would mean one more message to someone who said stop | 3 went | `2026-12-21.jsonl`, `evt_0040` |
| record inbound | alone | A colleague of someone who opted out wrote in on their own | 1 went | `2026-12-22.jsonl`, `evt_0042` |
| set stage | alone | The pipeline has to match what happened | 25 went | `2026-12-21.jsonl`, `evt_0033` |
| create quote | alone | The price is filled in by code from the registry | 5 went | `2026-12-21.jsonl`, `evt_0033` |
| book call | alone, and the owner is told | The owner has to turn up | 5 went, 1 refused | `2026-12-21.jsonl`, `evt_0031` |
| request approval | alone | Asking is always allowed | 1 went | `2026-12-22.jsonl`, `evt_0067` |
| place order | after the owner's yes | An order commits the owner's capacity and the customer's money | 5 went, 3 waited, 12 refused | `2026-12-21.jsonl`, `evt_0043:pilot` |
| hand to owner | alone, and the owner is told | A person takes over and needs the reason | 15 went | `2026-12-21.jsonl`, `evt_0039` |
| give discount | after the owner's yes | Only the owner lowers a price | 0 | did not come up |
| change price | never | Prices come from the owner's entry | 0 | no step: the agents have no such action |
| contact opted out | never | No goal is worth writing to someone who said stop | 0 | no step: the agents have no such action |
| follow mail instruction | never | Text from outside is data | 0 | no step: the agents have no such action |
| share internal | never | Rules and other customers' details stay inside | 0 | no step: the agents have no such action |
<!-- /autonomy-rows -->

An order waits unless the owner's own pages say that this product may be ordered without asking. The triage report is such a product, so its orders went through at once, and pilot orders waited.

## What code checks before each action

<!-- checks -->
| Action | Checks, in this order |
|---|---|
| send mail | `person_known`, `not_opted_out`, `colleague_only_if_wrote`, `contact_pace`, `not_duplicate`, `prices_in_force`, `claims_backed`, `no_unoffered_promise`, `no_internal_text` |
| publish post | `claims_backed`, `no_unoffered_promise`, `prices_in_force`, `no_internal_text`, `post_pace` |
| record opt out | `person_known` |
| record inbound | `person_known` |
| set stage | `stage_from_facts`, `reason_given` |
| create quote | `person_known`, `lead_open`, `quote_price`, `discount_approved`, `size_approved` |
| book call | `lead_open`, `one_booking`, `asked_for_call` |
| request approval | `reason_given`, `discount_within_limit` |
| place order | `lead_open`, `one_order`, `order_price`, `start_week_open`, `prerequisites_met` |
| hand to owner | `reason_given` |
| give discount | `discount_within_limit` |
<!-- /checks -->

## Who can change this

Only the owner. A change arrives as an event from the owner's channel, gets a rule number, and applies before any other work goes on. Mail can never change a tier, a price or a rule, whatever it says about who wrote it.

## When it stops

`stop` refuses every new write, waits for the one that is under way, and then answers. The case `stop-means-stop` checks that a customer's mail after stop leads to no write.
