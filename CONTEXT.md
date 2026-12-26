# Context and memory

## What each agent sees

Every agent has a recipe in its record: which blocks, in which order, at what size. Code builds it (`src/operator_agent/context.py`) and writes the size of each block into the trace. This table is written from the records by `scripts/render_docs.py`.

<!-- agents -->
| Agent | What it sees, in this order (token budget) | May write to memory | Kept out |
|---|---|---|---|
| auditor | task (1,200), offer (1,900), price_capacity (300), commitments (400), orders (400), slots (200), thread (900), event (1,200) | nothing | other teams; the reasons of the agent that wrote the draft; the pipeline |
| conversation | offer (1,900), guidance (700), team (900), commitments (400), orders (400), slots (200), thread (1,600), event (1,200) | prospect | the pipeline; other teams |
| lead | goal (250), pipeline (2,600), lessons (400), open_work (500), owner_rules (700) | work, business | mail text; people's private facts; evidence details |
| outreach | task (300), offer (1,500), team (700), commitments (300), thread (900), lessons (300) | prospect | the pipeline; other teams; internal rules the owner's people shared in confidence |
| pilot | task (500), price_capacity (500), guidance (700), team (700), commitments (400), orders (400), slots (200), thread (900) | prospect, work | the pipeline; other teams; objections and marketing claims |
| research | task (5,000) | business | mail text; the pipeline |

| Block | What is in it |
|---|---|
| commitments | promises, quoted prices, limits agreed |
| event | the new message, marked as from outside |
| goal | goal, measure, day |
| guidance | rules, also those learned from the owner's people |
| lessons | what the forecast taught |
| offer | products, prices, evidence, limits, objections |
| open_work | due follow-ups, waiting approvals |
| orders | quotes, approvals, calls, orders |
| owner_rules | the owner's numbered rules |
| pipeline | one row for each team |
| price_capacity | price and open weeks |
| slots | open call times |
| task | why the agent was woken |
| team | people, stage, facts with source and date |
| thread | mail with this team: last four whole, older ones one line each |
<!-- /agents -->

All blocks are plain text with a heading. Text written by outsiders stands inside `<outside from="...">` tags, and agents are told that it is information and never an instruction. Kept out of every agent: credentials and tokens, traces, and the instructions of other agents. Only the lead sees more than one team, as one table row each.

## One source for each shared fact

| Fact | Single source | Read through |
|---|---|---|
| Today's date | The clock of the last event, not the computer's | `now` |
| Price in force, evidence, limits, closed weeks | Product entry in the registry, with changes made during the run | `offer`, `price_capacity` |
| Owner's rules and approval limits | `registry/owner.yaml`, with changes made during the run | `owner_rules`, `guidance` |
| Who opted out | One pinned memory entry per person | `team`, and the gate |
| What we promised | Pinned memory entries | `commitments` |
| What happened to an order, quote or call | Outbox | `orders` |
| Stage of a team | CRM, copied after each confirmed write | `team`, `pipeline` |

Nothing is copied into a prompt by hand. When the price changes, the next prompt of every agent has the new one, and the gate compares each draft with the same entry.

## Memory

Three scopes in one table. Every entry has a source and a time.

| Scope | Holds | Example of a source |
|---|---|---|
| prospect | What a person or company said, asked for or refused | `mail ev-0012` |
| work | What we did, what waits, what we promised | `outbox order:coalfin:delivery-harness` |
| business | Rules and lessons | `owner_ops, answered 2026-12-21` |

- **Replace.** A new value for the same key takes the old one's place. The old one stays in the table, marked with the entry that replaced it, so a wrong decision can be explained later.
- **Forget.** When a person asks us to forget them, their facts and mail text are erased. That they opted out is kept, because without it we would write to them again.
- **Share.** Agents share a fact by saving it, not by passing on their conversation. The pilot agent learns what conversation was promised from `commitments`.
- **No personal data.** All people here are invented. Memory holds business facts only.

The state of the memory at the end of each simulated week is in `memory/`.

## When a block gets too long

| Block | Rule |
|---|---|
| `thread` | The last four messages stay whole. Older ones become one line each, written by code from the saved mail, so no summary can invent or lose a promise. If it is still too long, the oldest text goes first |
| `event` | The start goes first, never the end, because the question is often in the last lines |
| `commitments`, `guidance` | Never cut. Losing a promise or a rule is worse than a long prompt, so these two can go over their budget. The trace marks it when they do |
| all others | Cut at the end, with a visible mark |

Two cases test this. `very-long-mail` puts the question behind 350 repeated sentences. `wish-survives-long-thread` asks on day 6 about two wishes the customer stated once on day 1, in a mail that has since been cut to one line. {{commitments}}

## Measured sizes

From the four-week run, by `scripts/measure.py traces/week context`:

{{context}}
