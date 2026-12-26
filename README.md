# Operator agent

A small team of AI agents that runs the sales side of a software business for its owner. It finds out the rules, writes to prospects, answers them, books calls, places orders, follows up, and hands over what a person should decide. It keeps working across days, restarts and changes from the owner.

It was built for TRP2 week 3. The business is Cedarline, an invented company. Every prospect is invented too, and every address ends in `.example`. Nothing here can reach a real person.

## Evidence, readable without opening JSON

The raw traces, results and memory snapshots are in `traces/`, `evals/` and `memory/`. Every figure in the documents can also be checked on these pages, which `scripts/evidence.py` writes from the raw files:

1. [Architecture](evidence/1-architecture.md): one agent against several, case by case, and both products step by step through the same agents
2. [Context](evidence/2-context.md): what each agent really saw, compared with its recipe
3. [Memory](evidence/3-memory.md): the snapshot at the end of each week, with replaced entries
4. [Restarts](evidence/4-restarts.md): both kills and the action that was in flight
5. [Evals](evidence/5-evals.md): every version, before and after each fix, and all full runs, also the ones that went wrong
6. [Control](evidence/6-control.md): each tier, every refusal and approval, the injected instructions, the stop
7. [Costs](evidence/7-costs.md): one line for each model call
8. [Claims to prospects](evidence/8-claims-to-prospects.md): each claim with its evidence id

## Start

You need Python 3.12, [uv](https://docs.astral.sh/uv/), and the `claude` and `codex` command lines, both signed in.

```bash
uv sync
uv run pytest -q                      # no model is called
uv run operator-agent week --home var/week     # four simulated weeks against market/
```

Stop the week with Ctrl+C or `kill -9` and run the same command again. It continues from where it stopped.

Other commands:

```bash
uv run operator-agent show var/week --lead larkmere     # every step for one team: what came in, what each agent saw and decided
uv run operator-agent evals --name try -k 3             # the eval cases, three times each
uv run operator-agent evals --name before -k 3 --only same-follow-up-twice --variant before-follow-up-twice
uv run python scripts/measure.py var/week               # the figures quoted in the documents
uv run operator-agent serve                             # live runs on Sim Hours, needs .env (see .env.example)
```

## What to read

| Question | File |
|---|---|
| What is sold, at what price, with what proof? | [OFFER.md](OFFER.md) |
| Which rules did the owner give? | [RULES.md](RULES.md) |
| Who does what, and why several agents? | [ARCHITECTURE.md](ARCHITECTURE.md) |
| What does each agent see? | [CONTEXT.md](CONTEXT.md) |
| How did the four weeks go? | [RESULTS.md](RESULTS.md) |
| What went wrong, and what fixed it? | [FAILURES.md](FAILURES.md) |
| What may it do without asking? | [AUTONOMY.md](AUTONOMY.md) |
| Which claims are proven, and what is missing? | [CLAIMS.md](CLAIMS.md) |
| Where can I read the traces, results and memory without opening JSON? | [evidence/](evidence): eight pages, one for each question a reviewer asks |

| Folder | What is in it |
|---|---|
| `registry/` | Owner, products, agents and policy as data, with their schemas |
| `src/operator_agent/` | The agents' shared loop, memory, context, gate, outbox and front door |
| `src/operator_agent/sim/`, `market/` | The simulated market: 32 prospects, the owner's script, faults, and a judge |
| `evals/` | Cases with their origin, and results for each version |
| `evidence/` | The traces, results, memory and costs as readable pages, written from the raw files |
| `memory/`, `traces/` | Memory at the end of each simulated week, and every step of the run. A trace names the exact text an agent saw by its id; that text is in the `blocks.json` beside it |

## Models and frameworks

There is no agent framework. The loop is one file of about 240 lines, `executor.py`, because the parts that matter here (a saved plan, one outbox, one gate) have to sit exactly between the model and the action.

| Agent | Model | If it fails |
|---|---|---|
| lead, outreach, conversation, pilot | Claude Sonnet 5.6, low effort | GPT-6.3 Astra through Codex |
| research | Claude Opus 5.6, low effort | GPT-6.3 Astra through Codex |
| auditor | GPT-6.3 Astra, low effort | Claude Opus 5.6 |

The auditor runs on a different maker's model than the writers on purpose: it should not share their blind spots.

## What is mine and what is reused

- `src/operator_agent/world/mcp_http.py` is copied from my [week 2 delivery harness](https://github.com/tahirmohammedaman/trp2-week2-delivery-harness). `frontdoor/relay.py` and `llm.py` started there and were simplified.
- The first product in the registry is that harness. The second, the triage report, exists only as a registry entry and one sample.
- The simulator in `sim/` and most of `market/` were written by Codex (GPT-6.3 Astra) from my specification, then read through and run here. It is the test double, not the operator.
- The rest of the code, the registry and these documents were written with Claude Code (Claude Opus 5.6) for this project, and reviewed with Codex.
- Libraries: httpx, pydantic, PyYAML, jsonschema, python-dotenv, pytest.
