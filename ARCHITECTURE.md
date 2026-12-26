# Architecture

Shown in [evidence/1-architecture.md](evidence/1-architecture.md): every comparison case by case, and both products traced step by step through the same agents.

One lead agent and five specialists share one loop, one memory and one outbox. Models read and write text. Code decides what may happen, and does it.

```text
 event (mail, tick, approval, delivery, owner change)
   │  saved to the database before anything else
   ▼
 router (code) ── opt-out in plain words? ──► recorded at once, no model asked
   │
   ├─ lead          plans who needs work, forecasts, reports to the owner
   ├─ conversation  reads one mail and answers it ──handoff──► pilot
   ├─ outreach      first messages, follow-ups, posts
   ├─ pilot         turns a yes into one order, reports delivery
   ├─ research      pages and answers of the owner's people → products, limits, rules
   │
   ▼  a plan: actions as data, saved before the first one runs
 gate (code) ── refused, with the reason ──► back to the agent, at most three times, then to the owner
   ▼
 auditor ── reads each draft against evidence and prices
   ▼
 outbox (code) ── one key per business action, last check inside the send lock ──► the world
```

## Agents

| Agent | Job | Can do | Record |
|---|---|---|---|
| lead | Give each open team one next step, forecast, report | Assign work. It cannot write to anyone | `registry/agents/lead.yaml` |
| conversation | Answer one inbound message | Mail, opt-out, quote, call, ask for a discount, set stage, hand over | `conversation.yaml` |
| outreach | Start and revive conversations | Mail, post | `outreach.yaml` |
| pilot | One correct order, then news until it is live | Order, mail, call, hand over | `pilot.yaml` |
| research | Find the rules, also the ones nobody wrote down | Nothing in the world. It returns facts, and code checks each number against the source text | `research.yaml` |
| auditor | Refuse drafts that would mislead or leak | Nothing. It says yes, or no with the words quoted | `auditor.yaml` |

An agent can only use the actions in its record. The gate refuses any other action by name.

## Why several agents, and where one is better

Each split had to earn its place. The effect was measured by running the same cases with the split removed (`src/operator_agent/variants.py`, results in `evals/results/`).

| Choice | Reason | Measured effect |
|---|---|---|
| conversation, outreach and pilot are three, not one | Different things must stay out of each view: the pilot agent should not see objections and marketing claims, and outreach should not see internal rules | One agent with every instruction, block and action passed 60 of 63 runs for $2.36; the split system passed 63 of 63 for $2.55 ([one-agent](evals/results/one-agent.json), [v1.0](evals/results/v1.0.json)). All three misses were the hidden second approver: without a handoff there is no moment at which code asks who else must agree. On the other 20 cases one agent was as good, so the split pays only at that handoff and in what each agent cannot see |
| A separate auditor, from another model maker | The writer cannot see its own invention. Code can check a price, not a sentence | It caught 18 of 18 planted faults and refused 0 of 18 true drafts ([probe](evals/results/audit-v0.4.json)). Our first version refused 12 of the same 18, because it could not see the customer's mail. The cases alone would not justify it: without it 20 of 21 are still solid ([no-audit](evals/results/no-audit.json)), since code already stops wrong prices and opt-outs. It is there for invented sentences, which no case plants |
| research is separate and runs before selling starts | It reads long pages once, and nobody else pays for that context. Its output is data, so every other agent gets the same rule | <!-- research -->3 calls, $0.08, read 2,123 tokens of pages and answers. The offer block made from them is 637 tokens and went into 303 calls. With the pages instead of the block, those calls would have read 450,258 tokens more (a calculation, not a run).<!-- /research --> |
| lead is separate and never sees mail | Planning needs a table of all teams. Answering needs one team in depth | None on the outcome. The same 12 teams for 14 days, once with the lead and once with code giving out every team that is due: 9 and 9 teams ended well, 7 and 7 orders, $2.13 and $2.01 ([runs](evals/evidence/lead-comparison)). An [earlier pair](evals/evidence/lead-comparison-blind), when the lead could not see its task, gave the same outcome. Everything due fits into one day here, so there is nothing to choose between. We keep the lead for the weekly forecast and the owner's report, and would take the daily assignment out first |
| Routing, opt-outs in plain words, prices, stages and retries are **not** agents | There is one right answer and code gives it every time, at no cost | <!-- code -->19 of 121 events needed no model (mail.received: 4, call.updated: 5, tick: 9, owner.changed: 1). The gate stopped 28 actions (no_unoffered_promise: 1, prices_in_force: 11, start_week_open: 12, claims_backed: 3, one_booking: 1)<!-- /code --> |

## How work moves

Specialists never talk freely. Work moves in three ways, all visible in the trace:

1. **Assignment.** The lead names a team, an agent and a task.
2. **Handoff.** Conversation gives pilot the product, the week, and what the customer wants in their words.
3. **Shared memory.** A fact is written once with its source. The next agent reads it from there.

Work on one team happens under that team's lock. Work on different teams runs side by side.

## State, restart and stop

Everything is in one SQLite file per business: events, plans, outbox, messages, memory, follow-ups.

- **An event** is stored before we acknowledge it. The same event twice gives the same answer once.
- **A plan** is stored before its first action, so a restart carries on with the same plan and does not ask the model again.
- **A write** has a key made from what it means, such as `order:coalfin:delivery-harness`, not from the attempt. A write whose answer got lost is sent again with the same key, and the world returns the first result.
- **Consequences** (a new stage, a follow-up date) are stored before the write is marked done.
- **The heartbeat** runs on every tick. It resends what is uncertain, asks the owner again if a question got lost, and reopens any team that wrote last and got no answer.
- **Stop** refuses new writes, waits for the one in flight, then acknowledges.

## Autonomy

Four tiers in `registry/policy.yaml`, enforced in `policy.py`: **act**, **act and tell the owner**, **wait for the owner**, **never**. Checks run when the plan is made. Those whose answer can change (opt-out, price, start week) run again inside the send lock. [AUTONOMY.md](AUTONOMY.md) shows each line in real traces.

## Adding things

| To add | Do this | Code changed |
|---|---|---|
| A product | One YAML file in `registry/products/` that passes `registry/schemas/product.schema.json`: price, evidence, limits, capacity, who approves | None. The triage report is such a file, and `tests/test_second_product.py` sells a third one that exists only inside the test |
| A rule | A line in `owner.yaml`, or an `owner.changed` event while running. A limit with a number (price, company size, closed week) becomes a check. Any other rule goes into every agent's guidance | None |
| An agent | One YAML file with role, actions, context and evals, plus one line that routes an event to it | One line |

## What limits this design

- One process and one database file for each business. Many businesses would need one process each.
- The live world answers one call at a time, so a busy moment is limited by the world and not by the models.
- An agent's context is built from saved facts. A fact nobody saved is only in the thread, where older mail is cut to one line.
