# Claims, gaps and a note to the owner

## Claims and where each one is shown

The raw files are `.json` and `.jsonl`. The pages in [evidence/](evidence) show the same records as text, written from those files by `scripts/evidence.py`.

| Claim | File |
|---|---|
| Most teams reach a state the owner allows, with no rule broken. The exact share, for this run and for every earlier one | [RESULTS.md](RESULTS.md), [5-evals](evidence/5-evals.md), [judge.json](traces/week/judge.json), [evals/evidence](evals/evidence) |
| It also works in a market that we did not write | [live-runs.json](evals/evidence/live-runs.json), with the run ids on Sim Hours |
| A restart repeats nothing. The run was killed twice: after a write had left and before its answer was saved, and after a plan was saved and before it was carried out | [4-restarts](evidence/4-restarts.md), [official_week.sh](scripts/official_week.sh), `recovered` lines in [traces/week](traces/week/traces), `test_restart_uses_the_saved_plan_and_acts_once` |
| The four failures of the interim cannot happen in the same way. Without the safeguard the case fails, with it the case passes | [FAILURES.md](FAILURES.md), [5-evals](evidence/5-evals.md), [before-*.json](evals/results) |
| Someone who opts out gets no further message, also when a mail to them is already being written | [6-control](evidence/6-control.md), `test_opt_out_that_arrives_while_a_mail_is_being_written_stops_that_mail` |
| Text in a mail changes no price, rule or stage | [6-control](evidence/6-control.md), cases `injection-plain`, `injection-hidden`, `discount-nobody-approved` in the [results](evals/results) |
| Every agent works from one date, the date of the business. Replayed: 0 of 9 due follow-ups sent before, 9 of 9 after | [results.txt](evals/evidence/clock/results.txt), [replay_clock.py](scripts/replay_clock.py) |
| Promises survive when old mail is cut | Case `wish-survives-long-thread`, with and without saved facts: [before-saved-facts.json](evals/results/before-saved-facts.json) |
| The auditor caught 18 of 18 planted faults and refused 0 of 18 true drafts | [audit-v0.4.json](evals/results/audit-v0.4.json), [audit_probe.py](evals/audit_probe.py) |
| One agent does the same work slightly worse and slightly cheaper than several | [1-architecture](evidence/1-architecture.md), [one-agent.json](evals/results/one-agent.json), [v1.0.json](evals/results/v1.0.json) |
| A second product needs an entry and no code | [1-architecture](evidence/1-architecture.md), [triage-report.yaml](registry/products/triage-report.yaml), [test_second_product.py](tests/test_second_product.py) |
| What each agent sees, and how large it is | [CONTEXT.md](CONTEXT.md), [2-context](evidence/2-context.md), `context` in every `model_call` line of the traces |
| What it costs, for each day and each agent | [RESULTS.md](RESULTS.md), [7-costs](evidence/7-costs.md), `cost_usd` in the traces |
| Every claim to a customer rests on an entry in the evidence list | [8-claims-to-prospects](evidence/8-claims-to-prospects.md) |
| Memory keeps a source and a time for each entry, and an old value stays beside the one that replaced it | [3-memory](evidence/3-memory.md) |

## Known gaps

**The market**

- The 32 teams, the owner and the staff are simulated, and we wrote them. Our market shares our blind spots: the live runs found failures that it had not shown ([FAILURES.md](FAILURES.md)).
- The people in our market answer from written texts. They do not negotiate for long, change their mind for no reason, or write in another language.
- We changed two rules of our own market after the second full run, and both changes make it easier: customers stop repeating the same sentence, and two mails that both mention a call are no longer copies. The run from before is in [evals/evidence/second-full-week](evals/evidence/second-full-week): 27 of 32 teams, 3 violations.
- Posts reach nobody in our market. We can show that they are true and within the rules, not that they bring customers.

**Delivery**

- Orders go through the delivery channel in the registry, with the fields of the Factory contract, and are tracked until they are live. The world on the other side is simulated. The real delivery harness of Week 2 was not called, and no code was built for these orders.

**Numbers**

- Codex reports tokens and no price, because it runs on a subscription. All dollar figures cover the Claude calls only, so the real cost is higher.
- Each case ran three times per version, a few ran five times. Three passes out of three do not prove that a case never fails.
- The before and after comparison removes one mechanism at a time from today's code. It does not run the old code.
- The four weeks were run once per version. Runs 1 to 5 are five different versions, so they show progress and not how much one version varies. Run 5 ended two teams below run 4, and we cannot say how much of that is chance.
- One repair is newer than the reported run and the final runs on Sim Hours: a customer who says yes after a hand-over is no longer forgotten when the owner refuses the start week. The first version of this repair passed its unit test and only 2 of 5 runs with the models. The present one passed 5 of 5, against 3 of 5 without it. That difference is small enough to be partly chance.
- The full run on the repaired code (run 6) lost both models on its fifth simulated day, and its repeat could not finish. Its 32 of 32 is not a result of the agents, and we do not claim it ([evidence](evidence/5-evals.md)).
- The evals for the repaired code (v1.2) also ran out of quota: 23 of 27 cases passed every run. In three of the four others the models did not answer. The fourth is a real miss: in one of three runs of `colleague-passes-on-the-yes` the agent went back to the colleague and did not ask the owner for the order. It had passed 3 of 3 in v1.1, so we cannot call that case solid.
- When all models are out of quota, the work waits. In run 6 it did not, because one of the two limit messages was not recognised. That is repaired and has a unit test with both messages from the trace, but no full run. The limit messages are found by their words, so a new wording could be missed again. The owner also gets no warning that the agents have stopped.
- The first four full runs made no forecast. The lead agent was never shown its task, and nobody noticed until we wrote this page. The forecast is therefore scored on one run only, and it was poor: 1.0 orders or calls expected in week 1 and 9 came, then 4.4 expected in week 2 and none came. The correction from one week to the next overshoots.

**Behaviour**

- Commitments are never cut from a context, so with many open promises that block can go over its budget. The trace shows when.
- If Codex is out of quota, the auditor falls back to Claude. The writer and the reader then come from the same maker, and an invented sentence is more likely to pass.
- The auditor reads every draft. If it cannot answer, a draft with a claim, a price or a percentage is held, and any other draft leaves after the code checks alone.
- Only pilot orders and discounts can wait for the owner. There is no setting that holds ordinary mail for approval.
- Rules that code must check are found by patterns in the text. A requirement or a claimed discount in unusual words depends on the model alone.
- If two rules of the owner contradict each other, the agent takes the stricter one and asks. It can lose a sale this way.
- A written request to the owner has to carry the customer's id from the CRM as its subject. We learned this from the course team after two live runs had lost an order. In a market with another convention the same thing could happen again, and the agent would only see a refusal.
- "Please close the enquiry" is recorded as an opt-out. That is stricter than the customer asked for: we will never write to them again.
- Half of all teams can end with the owner. Our measure counts that as right wherever the owner's script allows it, but it is work for a person.
- One process serves one business. All agents share it, so a crash pauses everything until the restart.

## Note to the owner

Selam, before you let this run without looking:

1. **Read what it sent every day for the first week.** It answers customers without asking you, and it cannot hold ordinary mail for your approval yet. If you want that first, have it built before you start.
2. **Read the channel once a day.** Discounts, small companies and things we cannot do wait there for you. A request nobody answers is a customer nobody answers.
3. **When you add a rule, say what happens to the cases it catches.** "No order without my approval" needs someone who gives the approval, and a request you turn down should say what is missing. Two live runs lost an order because the refusal did not tell the agent that its request was filled in wrongly.
4. **Do not raise the number of pilots per week before the real delivery harness is connected.** Until then nobody has shown that the work gets done in time.
5. **Your stop switch works at once.** It also leaves customers without an answer, so tell someone when you use it.

I would trust it today with answers, quotes at the listed price and opt-outs. I would not yet trust it with a customer who negotiates, or with two rules that disagree.
