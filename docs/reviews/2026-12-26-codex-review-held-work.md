# Review of held orders and held mail, 26 December

Asked: GPT-6.3 Astra, read-only, on the changes from 16ed8b2 to 61c8e36. All ten findings were reproduced and fixed. Each has a test in [tests/test_review_three.py](../../tests/test_review_three.py) that fails on the reviewed code. The text below is the reviewer's own.

I found **10 reproducible defects** in `16ed8b2..61c8e36`, ordered by severity. I verified the sequences against the simulated market using in-memory databases. No files were changed.

All file references below are relative to `src/operator_agent/`.

### 1. An approval can release the wrong product — Critical

**`operator.py:488, 602–606, 679–680`**

- **Trigger:** A small company requests a $1,200 pilot and a $180 triage report. Both initial approval requests use the company ID as their subject. The pilot remains pending. The report is rejected twice, then its first approval changes to approved. An owner chat triggers rechecking.
- **Consequence:** `check_approvals` deletes the approval record before calling `on_approval`. The subject lookup finds the pilot first. I reproduced a **$1,200 pilot placed using the $180 report approval**, while the report remained waiting.
- **Smallest fix:** Preserve the request metadata when reopening and resolve requests by approval ID from the `approvals` dictionary. Clear only the decision fields.

### 2. A lost mail receipt followed by the daily limit sends the message twice — Critical

**`operator.py:751–757, 791–800`**

- **Trigger:** The channel has used 24 of 25 messages. Mail A succeeds, but its response is lost, leaving it planned. Mail B receives `rate_limit` and sets `mail_full`. Recovery retries A that day, and `_hold` adds `held_since` to it. The next day, A goes out under a new idempotency key.
- **Consequence:** The customer receives A twice. The simulator recorded a `duplicate_message` violation, breaking R7.
- **Smallest fix:** Change the idempotency key only after that particular mail receives a definitive `rate_limit` refusal. Preserve the original key for attempts with uncertain outcomes.

### 3. Held outreach bypasses a new company-size restriction — High

**`operator.py:751–762`, `policy.py:84–92, 126–139`**

- **Trigger:** A first-contact mail is held because the channel is full. The owner subsequently prohibits outreach to companies below ten employees. The intended recipient works for a company of eight. The next heartbeat retries the mail.
- **Consequence:** The outreach is sent despite the owner's new restriction. `_overtaken` checks opt-outs and newer mail, while `Gate.recheck` omits `contact_pace`, which enforces the size restriction.
- **Smallest fix:** Recheck the current outreach eligibility for held first-contact and follow-up mail immediately before sending.

### 4. A virtual-time jump sends yesterday's price before applying an effective owner change — High

**`operator.py:616–620`, `onboarding.py:377–385`**

- **Trigger:** On day one, the owner schedules a price increase from $1,200 to $1,400 effective on day two. A $1,200 answer without a standing quote is held. The next live heartbeat jumps to day five.
- **Consequence:** Heartbeat resends the mail before calling `due_changes`. The old registry price passes validation. I reproduced a `wrong_price` violation.
- **Smallest fix:** Apply due owner changes before replaying planned writes. Use the same ordering during recovery after refreshing virtual time.

### 5. The second request can decline an already placed order — High

**`operator.py:503–525, 595–606`**

- **Trigger:** Approval A is rejected as unnecessary, creating approval B. While B is pending, the owner changes A to approved. Chat rechecking releases the order and the customer receives confirmation. B subsequently arrives rejected with the usual “no approval needed” explanation.
- **Consequence:** The rejection branch runs even though the order is already `done`. The customer receives a contradictory refusal and the CRM stage becomes `declined`. The delivery order remains active.
- **Smallest fix:** Under the lead lock, treat a completed order as terminal for sibling approval decisions. Record the late response without running the refusal or notification path.

### 6. The automatic quote cancels an approved discounted order — High

**`operator.py:217–225, 665–667, 723–729`**

- **Trigger:** A customer has an approved 10% discount with no standing quote. Their $1,200 pilot enters approval at $1,080. The automatic quote is created with `discount_pct: 0`.
- **Consequence:** The new $1,200 quote takes precedence over the approved discount in `price_for`. When the owner approves the $1,080 order, `_release` refuses it with `price changed while waiting`. I reproduced both amounts and the rejection.
- **Smallest fix:** Derive the automatic quote's discount from the effective order price and its recorded approval. Verify that the resulting quote matches the waiting order amount.

### 7. A later approval delivered as an event is ignored — High

**`operator.py:500–502, 589–606, 625`**

- **Trigger:** Both requests are rejected and the order is declined. The owner changes the second decision to approved. A new `approval.decided` event arrives with that same approval ID. No insider chat follows.
- **Consequence:** `on_approval` returns `"Already applied."` because the stored decision is rejected. Ordinary heartbeats also skip decided requests. The approved order stays declined indefinitely.
- **Smallest fix:** Allow the specific rejected-to-approved transition inside `on_approval`, under the lead lock. Route event delivery and polling through that same transition, while continuing to ignore identical decisions.

### 8. A polled reversal places the order without telling the customer — High

**`operator.py:523, 606`, `executor.py:94–96`**

- **Trigger:** Polling discovers the second rejection. The pilot sends the refusal under step `poll:ap_2`. Later, an insider chat causes polling to discover that `ap_2` is approved.
- **Consequence:** `_release` places the order, but the executor returns the previously completed refusal plan because both decisions use `poll:ap_2`. `_answered` also finds the previous refusal. I reproduced an active order whose customer's last message said nothing was ordered.
- **Smallest fix:** Include the decision in the deterministic processing step ID, such as `poll:ap_2:approved` and `poll:ap_2:rejected`.

### 9. A held refusal can disappear permanently — High

**`operator.py:519–525, 626–636, 751–757, 803–809`**

- **Trigger:** The second rejection arrives when the mail channel is full. The pilot writes “We cannot start today. Nothing has been ordered.” The mail is held, and the lead becomes `declined`. Heartbeat subsequently rejects the held mail because it contains “today”.
- **Consequence:** The customer never receives the refusal. The unanswered-mail recovery excludes declined leads. The CRM nevertheless records that the customer was told.
- **Smallest fix:** Persist the pending customer notification separately from the lead stage and regenerate outdated notifications from their original approval decision. Only record that the customer was told after successful delivery.

### 10. Restarting between the approval request and quote creation loses the quote — Medium

**`operator.py:366–371, 648–652, 663–668`**

- **Trigger:** Persist a waiting order and successfully submit the approval request. Kill the process immediately after `_ask_for_order` returns, before the automatic quote is created. Restart and recover.
- **Consequence:** The resumed action finds the existing waiting row and returns immediately. `_ask_again` finds the existing approval and skips it. The order remains waiting with no quote. I reproduced this with one approval and zero quotes after recovery.
- **Smallest fix:** Extract quote creation into an idempotent `ensure_waiting_quote` operation and call it for both newly waiting orders and recovered waiting orders.