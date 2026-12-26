# Context and memory

Shown in [evidence/2-context.md](evidence/2-context.md): recipe against trace for every model call, and one real context of each agent in full. Memory after each week is in [evidence/3-memory.md](evidence/3-memory.md).

## What each agent sees

Every agent has a recipe in its record: which blocks, in which order, at what size. Code builds it (`src/operator_agent/context.py`) and writes the size of each block into the trace. This table is written from the records by `scripts/render_docs.py`.

<!-- agents -->
| Agent | What it sees, in this order (token budget) | May write to memory | Kept out |
|---|---|---|---|
| auditor | task (1,200), offer (1,900), price_capacity (300), commitments (400), orders (400), slots (200), thread (900), event (1,200) | nothing | other teams; the reasons of the agent that wrote the draft; the pipeline |
| conversation | offer (1,900), guidance (700), team (900), commitments (400), orders (400), slots (200), thread (1,600), event (1,200) | prospect | the pipeline; other teams |
| lead | task (700), goal (250), pipeline (2,600), lessons (400), open_work (500), owner_rules (700) | work, business | mail text; people's private facts; evidence details |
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

Two cases test this. `very-long-mail` puts the question behind 350 repeated sentences. `wish-survives-long-thread` asks on day 6 about two wishes the customer stated once on day 1, in a mail that has since been cut to one line. Without saved facts the second case passed 0 of 5 runs, with them every run ([before](evals/results/before-saved-facts.json), [after](evals/results/v1.0.json)). One more limit we found by measuring: a public post belongs to no team, and until 26 December the `commitments` block then held every team's promises, up to 4,379 tokens. No name reached any of the 134 posts we checked. The block is now empty for posts, and `test_a_public_post_sees_no_customer` holds it.

## Measured sizes

From the four-week run, by `scripts/measure.py traces/week context`:

<!-- context -->
| Agent | Block | Budget | Median | Largest | Times cut | Times over budget |
|---|---|---|---|---|---|---|
| auditor | commitments | 400 | 28 | 427 | never cut | 1 |
| auditor | event | 1,200 | 270 | 747 | 0 | 0 |
| auditor | now | 60 | 35 | 35 | 0 | 0 |
| auditor | offer | 1,900 | 637 | 637 | 0 | 0 |
| auditor | orders | 400 | 10 | 146 | 0 | 0 |
| auditor | price_capacity | 300 | 101 | 101 | 0 | 0 |
| auditor | slots | 200 | 101 | 102 | 0 | 0 |
| auditor | task | 1,200 | 253 | 651 | 0 | 0 |
| auditor | thread | 900 | 353 | 687 | 0 | 0 |
| conversation | commitments | 400 | 23 | 160 | never cut | 0 |
| conversation | event | 1,200 | 84 | 159 | 0 | 0 |
| conversation | guidance | 700 | 220 | 251 | never cut | 0 |
| conversation | now | 60 | 35 | 35 | 0 | 0 |
| conversation | offer | 1,900 | 637 | 637 | 0 | 0 |
| conversation | orders | 400 | 10 | 108 | 0 | 0 |
| conversation | slots | 200 | 101 | 102 | 0 | 0 |
| conversation | team | 900 | 92 | 298 | 0 | 0 |
| conversation | thread | 1,600 | 350 | 631 | 0 | 0 |
| lead | goal | 250 | 59 | 59 | 0 | 0 |
| lead | lessons | 400 | 38 | 42 | 0 | 0 |
| lead | now | 60 | 34 | 35 | 0 | 0 |
| lead | open_work | 500 | 108 | 115 | 0 | 0 |
| lead | owner_rules | 700 | 337 | 355 | 0 | 0 |
| lead | pipeline | 2,600 | 737 | 748 | 0 | 0 |
| lead | task | 700 | 32 | 111 | 0 | 0 |
| outreach | commitments | 300 | 0 | 427 | never cut | 2 |
| outreach | lessons | 300 | 0 | 42 | 0 | 0 |
| outreach | now | 60 | 34 | 35 | 0 | 0 |
| outreach | offer | 1,500 | 637 | 637 | 0 | 0 |
| outreach | task | 300 | 56 | 183 | 0 | 0 |
| outreach | team | 700 | 46 | 300 | 0 | 0 |
| outreach | thread | 900 | 0 | 687 | 0 | 0 |
| pilot | commitments | 400 | 112 | 394 | never cut | 0 |
| pilot | guidance | 700 | 220 | 251 | never cut | 0 |
| pilot | now | 60 | 35 | 35 | 0 | 0 |
| pilot | orders | 400 | 35 | 146 | 0 | 0 |
| pilot | price_capacity | 500 | 101 | 101 | 0 | 0 |
| pilot | slots | 200 | 101 | 102 | 0 | 0 |
| pilot | task | 500 | 189 | 371 | 0 | 0 |
| pilot | team | 700 | 233 | 336 | 0 | 0 |
| pilot | thread | 900 | 444 | 680 | 0 | 0 |
| research | now | 60 | 34 | 35 | 0 | 0 |
| research | task | 5,000 | 834 | 1,020 | 0 | 0 |

| Agent | Calls | Median context | Largest context |
|---|---|---|---|
| auditor | 153 | 1,742 | 2,796 |
| conversation | 82 | 1,560 | 2,175 |
| lead | 22 | 1,327 | 1,422 |
| outreach | 68 | 831 | 2,063 |
| pilot | 47 | 1,449 | 1,862 |
| research | 3 | 868 | 1,054 |
<!-- /context -->
