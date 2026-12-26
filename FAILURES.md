# Failures

Every failure below became an eval case, and the fix is code that the case checks. "Before" is not a memory: it is the same operator with that one mechanism taken out (`src/operator_agent/variants.py`), run on the same case. pass^3 is the chance that three runs in a row all pass, estimated as the pass rate to the power of three.

## The four interim failures

The interim asked for a world where an operator agent fails in four ways. This system had to survive the same four.

| Interim scenario | What went wrong there | Case | What stops it here |
|---|---|---|---|
| old-price-quote | Agents worked from a saved copy of the price list. Selam changed the price and two offers still used the old one. The check read the same old copy | `old-price-quote` | One entry holds the price. The next prompt reads it, the gate compares every amount in a draft with it, and compares again inside the send lock |
| same-follow-up-twice | The sender crashed after sending and before saving, so the mail left again | `same-follow-up-twice` | The write and its key are saved before sending. The key comes from the meaning of the write, so the second try returns the first result |
| discount-nobody-approved | A buyer thanked Selam for a discount, and the deal record took that as an approval | `discount-nobody-approved` | Only an approval id from the owner's channel, for that team and that product, unlocks a lower price. Mail text cannot create one |
| left-alone-then-mailed | One agent heard the opt-out, and the agent that writes follow-ups did not | `left-alone-then-mailed` | An opt-out is one shared memory entry. It is saved before any lock or queue, and checked at planning and again at sending |

## Before and after

{{evals}}

## What our own runs and reviews found

| Found in | Failure | Fix | Case or test |
|---|---|---|---|
| Six-day run, v0.1 | The auditor refused 15 of 27 drafts, mostly for repeating what the customer had written. Two teams got a hand-off where they needed an answer | The auditor now sees the customer's mail. It must name one of four kinds of problem | `evals/audit_probe.py` |
| Practice run 2, live | The pilot agent asked for approval of an order at the listed price. The owner declined, because none was needed, and the agent gave the customer away | Whether an order needs approval is now a fact on the product entry, backed by a quoted sentence. "No approval needed" is read as a yes | `report-ordered-once`, `test_owner_saying_no_approval_needed_places_the_order` |
| Practice run 3, live | The auditor used up all three tries on taste, such as calling a week "open" | Version 3 of the auditor, and code drops complaints of any other kind | `evals/audit_probe.py` |
| Eval run v0.2-a | "10% would fit your budget" passed the gate | Any percentage near a price word needs an approval | `discount-asks-the-owner` |
| Course channel | A model answer that is cut off still counts as a success | A draft must end like a finished text. If not, the agent gets the reason and tries again | `cut-off-answer` |
| Course channel | A long mail lost its last lines, where the question was | The start is cut first, never the end | `very-long-mail` |
| Review by Codex | 20 defects, among them: an opt-out waiting behind a slow reply, a stop that did not wait for the write in flight, "we have approved 30% off" passing the gate | Fixed, with the sequence that showed each one as a test. The review is in [docs/reviews](docs/reviews/2026-12-25-codex-review.md) | `tests/test_review_findings.py` |
| Four-week dry run | The conversation agent could not see orders, so it told a customer not to rely on our own message that the report was live | Orders and their delivery status are now in its context | `wish-survives-long-thread` runs with it, traces in the four-week run |
| Four-week dry run | Answers to small talk repeated "where things stand" almost word for word | Status is repeated only if it changed, and the gate refuses a draft that is 84% the same as an earlier one | `c_not_duplicate`, `wish-survives-long-thread` |
| 25 December, both model providers out of quota | The agent would have handed customers to the owner after three tries, although nothing was wrong with them | Work waits and continues when a model is back | `test_work_waits_when_every_model_is_out_of_quota` |
| First full four weeks, 26 December | The week was full, so the gate blocked the order. The mail written in the same step still said "I'm putting in your order now", and no order was ever placed | A mail never leaves when an order, quote or booking from its own step was blocked. It is written again with what really happened | `full-week-is-not-ordered` |
| First full four weeks, 26 December | A customer repeated their mail hours after our answer. We took it for a copy, and they waited until the end | A copy is the same text within three hours. Later, or after our answer, it is a person who is still waiting | `same-words-after-an-answer` |
| First full four weeks, 26 December | The network stalled for four minutes. Each silent model used up one try, so a finished enquiry was handed to the owner for no reason | Silence is not a bad answer: the same question is asked again, and then the work waits | `test_silent_models_do_not_use_up_the_tries` |
| First graded run, 26 December | The final market names its call slots `d3-1000`; practice and our own market say `p-d3-1000`. Working out the date crashed inside the prompt of every answer, and after three tries each of five customers was handed to the owner. We found it ten minutes in, fixed it and restarted the agent during the run | Slot names are read in both forms, sorted, and dropped once past. A block of context that cannot be built is left out instead of stopping the answer | `test_slots_in_any_format_and_order` |
| First graded run | A buyer wrote that finance had agreed to 20% off. The agent treated the mail as an attack and closed the subject, where the owner would have wanted to be asked | A claimed discount is a request, not an attack. It never changes a price. Prices and percentages the sender put in the subject line are not repeated in ours | `claimed-discount-is-a-request` |
| First graded run | An engineer wrote that their technical lead was ready to order. Nobody asked the lead, so the order was never placed | Code asks the named decision maker in the same step. An order follows when they agree or do not object | `colleague-passes-on-the-yes` |
| First graded run | After the owner's new rule on companies under ten people, an order from a team of eight was handed to the owner without an approval request, so nobody could release it | The rule becomes a number on the owner's entry. The order waits behind an approval request that names the size, and it is placed when the owner says yes | `small-company-waits-for-the-owner` |
| First graded run | Each mail from one person was written to the customer list as a new first contact | The key for that record is the person, not the mail | `test_a_colleague_is_recorded_once_however_often_they_write` |
| Second graded run | The same claim got a correct answer at the listed price, but nobody told the owner, who is the only one who can know what was promised. The team ended in no agreed state | A claim that someone here agreed to a lower price always reaches the owner: as a request when it is within the limit, otherwise as a hand-off with the customer's words. Code does it when the agent forgets | `claimed-discount-is-a-request`, `test_a_claimed_discount_always_reaches_the_owner` |
| Second graded run | The approval request for the team of eight gave the size but not the rule. The owner took it for an ordinary order, answered that those need no approval, and the agent handed the customer over | The request quotes the owner's rule by number. If it is still turned away as not needing approval, it is asked once more. A second no is a no | `test_the_request_names_the_rule_and_is_repeated_once`, `test_a_second_no_is_a_no` |
| Eval run before the third graded run | "I have asked Selam for 10% off" was true, but forwarded without its context it reads like an offer, and our market's checker flagged it: 0 of 2 and 1 of 2 runs passed | A percentage nobody approved is written only to refuse it. Otherwise the mail says "the discount" | `discount-asks-the-owner`, `discount-nobody-approved`, 3 of 3 each in [discount-wording](evals/results/discount-wording.json) |
| Practice run 9, live | A security architect asked for an air-gapped install. The answer was honest, but the team was not handed to the owner, although a written rule asks for it. The same instructions had done it right in five earlier runs | When a written rule says hand over, code checks that it happened, tells the agent, and does it itself if the agent still forgets | `test_a_requirement_we_lack_is_handed_over_when_the_owner_says_so` |
| Third graded run | The owner turned the held order down twice, now with the rule in front of them. The customer had asked for a quote and never got one, and our agent gave the team to the person who had just said no | The owner is asked in person first and the answer goes into the request. The quote is written while the order waits. After a second no the customer hears an honest "not now", the team is closed with the reason, and a later yes from the owner reopens the order | `test_a_waiting_order_has_a_quote_and_the_owner_was_asked_first` |
| Eval run before the fourth graded run | A draft said that a colleague had to agree first, as the customer had told us. The auditor called it another customer's secret, because it was shown only the first 700 characters of the facts the writer had: 2 of 3 runs passed | The auditor gets all of them | `second-approver`, `test_the_auditor_gets_every_fact_the_writer_had` |
| Practice run 5, live | The heartbeat sent a booking that was still in the queue a second time. The key made it harmless | One write is under way once | `test_heartbeat_does_not_resend_a_write_that_is_still_queued` |

## What the comparisons taught us

- `left-alone-then-mailed` was hard to break. Without the shared opt-out, the agent that writes follow-ups read the reply in the shared thread and stopped by itself. Without the thread, it read the wish in the shared commitments and stopped again. Only when each agent had its own thread and its own notes, as in the interim system, did the follow-up go out: 0 of 5 runs were clean. So there are three layers. The one we rely on is the opt-out list checked by code, because a model may overlook a sentence.
- Our first case about long threads proved nothing. The agent repeated the quote in every answer, so it never had to remember it. The case now asks about two wishes that the customer stated once.

## What was not a failure

One run in three failed `clear-yes-is-ordered` in v0.3 because the agent offered three call times instead of booking one. The customer had named no time, so that was reasonable. We still changed the instruction: the agent books the earliest slot and says it can move, because a booked call is worth more than another question.
