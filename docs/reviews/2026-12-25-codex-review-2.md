I found **12 defects, all CONFIRMED**. The most serious can cause contact after an opt-out, duplicate orders, unapproved prices and a stalled live run.

I reviewed `a49794f..d745f8e` and the uncommitted changes in `relay.py`, `onboarding.py` and `variants.py`. I reproduced the findings with `live=True`, controlled model responses, a fake world transport and in-memory SQLite. The sandbox rejected temporary-directory creation, so I ran the reproduction scripts entirely in memory. No repository files were changed. I did not read `.env`, `var/` or `.private/`, or contact the live world.

Paths below are relative to `src/operator_agent/`.

## Critical

### 1. A recognized opt-out can still receive mail — CONFIRMED

`executor.py:134–135`, `operator.py:239–246, 321–324, 650–654`

**Sequence.** The customer writes “I'd prefer no more emails.” The model correctly identifies the opt-out. CRM is unavailable, leaving `record_opt_out` planned. A delivery update arrives. I reproduced the delivery email being sent while `opted_out()` returned false.

I also reproduced recovery sending planned outreach before processing an already persisted, open unsubscribe event.

**Impact.** A direct violation of the grading requirement, even when the agent correctly recognizes the customer's wishes.

**Smallest fix.** Persist local suppression immediately upon recognition, independently of CRM success. During recovery, process outstanding suppression events before replaying customer-facing writes.

### 2. A lost order response can produce two orders — CONFIRMED

`operator.py:573–577, 607–624`, `policy.py:245–262`

**Sequence.** CRM commits a week-1 order, but its response is lost. The outbox remains planned. By recovery, week 2 has begun. The new recheck marks the original order refused because week 1 has passed. A subsequent order attempt generates a different ID.

My fake CRM recorded both orders.

- `L-delivery-harness`
- `L-delivery-harness-2`

**Impact.** The same purchase consumes capacity twice and may create two financial commitments.

**Smallest fix.** Distinguish an uncertain submission from a confirmed refusal. Reconcile uncertain orders using their original order ID before permitting a replacement ID.

### 3. Queued quotes and orders still use stale prices — CONFIRMED

`operator.py:567–577, 614–615`, `policy.py:83–91, 233–234, 249–251`

**Sequence.** A quote and order are prepared at $1,200 while the world lock is occupied. The owner raises the price to $4,500. I released the lock and observed these calls in order.

| World call | Amount |
|---|---:|
| `crm_apply_owner_policy` | $4,500 |
| `crm_create_quote` | $1,200 |
| `crm_submit_delivery_order` | $1,200 |

The recheck examines the original action. Neither price check compares the serialized outgoing amount against the current applicable price. I also reproduced an order leaving after its approval tier changed from `act` to `wait`.

**Impact.** The CRM and customer commitments disagree with the owner's current policy.

**Smallest fix.** Revalidate the actual serialized amount, applicable approval and current tier inside the world lock. Replan confirmed-unsent actions whose terms have changed.

### 4. A rejection can authorize the order and disable approval globally — CONFIRMED

`operator.py:397–404, 406–414`

**Sequence.** A pilot awaits approval. The owner rejects it with the note “Reports do not need approval, but this pilot is rejected.” The regex matches `not need approval`, converts the rejection into approval and patches the global pilot approval setting to `act`.

I observed the rejected order being submitted and subsequent pilots acquiring the `act_tell` tier.

**Impact.** An explicit rejection becomes a sale. Future unrelated pilots bypass approval too.

**Smallest fix.** Make the structured decision authoritative. Apply changes to standing approval policy only through a separately validated, product-scoped owner change.

### 5. One unfinished tick recursively replays itself hundreds of times — CONFIRMED

`operator.py:250–274, 476–490`

**Sequence.** A tick encounters exhausted model quota and remains open. On the next pulse, `_open_events()` processes that tick directly. Its heartbeat calls `_open_events()` again. The recovered tick has no active entry in `_running`, so it selects itself repeatedly.

In Python 3.12, I observed **247 attempts and 248 world calls** from one unfinished tick and the recovery pulse.

**Impact.** Even at 0.2 seconds per call, this consumes roughly 50 seconds. Slow calls can consume much of the graded hour. Multiple unfinished ticks compound the problem.

**Smallest fix.** Disallow nested event recovery. Claim each recovered event before executing it, and prevent a recovered tick from starting another recovery sweep.

## High

### 6. A queued question can contact someone after their opt-out — CONFIRMED

`onboarding.py:110–118, 124–141`, `world/client.py:108–123`

**Sequence.** `check_deal()` checks that the customer has not opted out, then queues `ask_person` behind another world call. The unsubscribe arrives. The priority lock dispatches `crm_record_opt_out` first, followed by the already queued `ask_person` to that customer.

I observed that exact call order.

**Impact.** The operator contacts an opted-out customer through the question channel despite having already recorded the opt-out.

**Smallest fix.** Supply a `still_ok` suppression check for customer-directed `ask_person` calls, including retries. Keep insider interviews separate.

### 7. The owner's change is declared complete after propagation fails — CONFIRMED

`onboarding.py:317–323, 338–343, 345–366`

**Sequence.** The owner raises the price and closes week 2. CRM is unavailable and research is out of quota. The local price changes, the week remains open, and the operator tells the owner that the change is in force.

I restored both services and called recovery. No additional CRM policy attempt occurred. The event was already in `changes_spread`.

**Impact.** Different parts of the business permanently operate under different rules. The owner receives a false assurance.

**Smallest fix.** Persist each unfinished propagation operation. Mark the change complete only after all required operations succeed. Hold affected commitments while propagation remains incomplete.

### 8. Failed interviews can permanently hide the owner's rules — CONFIRMED

`onboarding.py:62–86, 99–120`, `operator.py:469–472`

**Sequence.** With `owner_finance`, `owner_ops` and `p_owner` present, initial onboarding asks only the specialists. The background interview with `p_owner` fails. Subsequent pulses retry round 1, which explicitly excludes `p_owner`.

I restored the service, repeated boot and ran 22 pulses. There was **no further question to `p_owner`**.

The initial round also waits for up to four serialized specialist questions before readiness, potentially consuming 80 seconds before the first replies.

**Impact.** An entire source of hidden rules can remain undiscovered throughout the run.

**Smallest fix.** Maintain a durable queue of unanswered questions per insider. Ask one essential question of each person first, retry outstanding questions across restarts, and prioritize remaining research behind safe customer replies.

### 9. The approval-rule parser reverses ordinary owner instructions — CONFIRMED

`onboarding.py:209, 251–254, 273–279`

**Sequence.** I supplied exact owner sentences as the research agent's extracted quotations.

| Owner's actual instruction | Operator's decision |
|---|---|
| Every pilot requires approval without exception. | Submit immediately |
| Every pilot order needs my approval, even without a discount. | Submit immediately |
| No approval is needed for standard pilot orders. | Wait for approval |

The first two fail because the regex rejects sentences containing `exception` or `discount`. The third passes its narrow negation check.

**Impact.** Orders bypass mandatory approval or wait unnecessarily for the owner.

**Smallest fix.** Extract an explicit approval mode and scope alongside the supporting quotation. Validate the interpretation, and resolve ambiguous cases with the owner before committing.

### 10. Discount approvals remain usable outside their authorized terms — CONFIRMED

`operator.py:136–166`, `policy.py:151–158, 225–234`, `executor.py:188–191`

**Sequence.** A 10% approval exists for the report. A draft offers 10% off the delivery pilot. The mail gate gathers discounts across all products. The auditor returns `{"ok": false}` without a problems list, and the email leaves.

Separately, I lowered the owner's discount ceiling from 10% to zero. A new discounted quote and order still went through at $1,080 using the old approval.

**Impact.** Customers receive unauthorized offers, and new commitments can exceed the owner's current discount ceiling.

**Smallest fix.** Bind approvals to product, applicable price and policy version. Recheck the current ceiling for new commitments. Require an explicit positive audit result for discount-bearing drafts.

### 11. Order failure handling sends duplicate or false confirmations — CONFIRMED

`executor.py:98–107`, `operator.py:365–385`

**Sequence.** An order is refused. The executor generates a corrective reply under `:facts`. `run_pilot()` independently sees the refusal and generates another under `:again`.

I received both messages from one inbound purchase request.

> We cannot place that order yet. Would another week work?

> Could we try week three instead?

With CRM unavailable, I also reproduced the fallback sending “The order is placed” while the order remained `planned`. A waiting order can likewise retain its original confirmation draft.

**Impact.** Customers receive duplicate replies or believe an unconfirmed purchase has succeeded.

**Smallest fix.** Give one component responsibility for the final order response. Generate it from the actual persisted outcome, and allow exactly one reply for that outcome.

### 12. One person's opt-out prevents a colleague booking a requested call — CONFIRMED

`operator.py:344–345, 650–654`, `policy.py:83–89, 203–209`

**Sequence.** Person A opts out, making the lead's stage `opted_out`. Person B at the same company independently requests a call. The operator successfully records B's inbound contact. The initial gate permits the booking because this is inbound mail.

The dispatch recheck passes `event=None`, so `c_lead_open()` rejects the same booking. I reproduced the refusal `outdated: L is opted_out.`

**Impact.** A legitimate interested colleague cannot progress, even though the opt-out belongs only to A.

**Smallest fix.** Preserve independently established inbound eligibility in the persisted booking action. Recheck the requesting person's eligibility separately from the team's aggregate stage.

---

**Fix priority for the graded run:** I would address findings 1–6 first. They expose direct grading violations or can consume the run's available time. Findings 7–10 are the next priority because they determine whether the operator follows the business it actually discovers.