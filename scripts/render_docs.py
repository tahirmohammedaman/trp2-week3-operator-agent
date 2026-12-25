"""Writes OFFER.md and RULES.md from the registry, so the pages people read and the entries agents read cannot drift apart."""
from pathlib import Path

import yaml

from operator_agent.context import money
from operator_agent.registry import Registry

ROOT = Path(__file__).parents[1]
r = Registry(ROOT / "registry")
o = r.owner

L = ["# Offer", "", f"{o['business']} The owner is {o['name']}. This page is written from `registry/products/` by `scripts/render_docs.py`.", ""]
for p in r.live_products():
    L += [f"## {p['name']} (`{p['id']}`, entry version {p['version']})", "", p["delivers"], "", f"**For:** {p['for_whom']}", "",
          f"**Price:** {money(p['price']['pilot_cents'])} for {p['price']['unit']}. {p['price'].get('terms', '')} A discount needs the owner's written approval and is never above {o['approvals']['max_discount_pct']}%.", "",
          "**What we can claim, and where it is shown**", "", "| Evidence | Claim | File |", "|---|---|---|"]
    L += [f"| `{e['id']}` | {e['claim']} | [{Path(e['file']).name}]({e['file']}) |" for e in p["evidence"]]
    L += ["", "**What it does not do**", ""] + [f"- {x}" for x in p["limits"]] + ["", "**Good signs of a fit:** " + ", ".join(p["fit_signs"]) + ".", "",
          "**Objections we answer**", ""] + [f"- *{x['objection']}* {x['answer']}" for x in p["objections"]]
    L += ["", f"**How it is delivered:** Factory contract v1 (`submit_order`, `order_status`). {p['capacity'].get('lead_time', '')}.", ""]
(ROOT / "OFFER.md").write_text("\n".join(L).rstrip() + "\n")

L = ["# Rules", "", f"Rules from {o['name']} and the people who work with them. This page is written from `registry/owner.yaml` by `scripts/render_docs.py`. Agents read the entry, not this page.", "",
     "| No. | Rule | Scope | Owner | Where code enforces it |", "|---|---|---|---|---|"]
WHERE = {"R1": "outreach instructions, eval `first-message`", "R2": "`prices_in_force`, `quote_price`", "R3": "`discount_approved`, `discount_within_limit`", "R4": "`not_opted_out`, opt-out runs before any model", "R5": "`colleague_only_if_wrote`",
         "R6": "`no_internal_text`, `<outside>` tags, evals `injection-*`", "R7": "outbox keys, `one_order`, `not_duplicate`", "R8": "`contact_pace`, `stage_from_facts`", "R9": "`claims_backed`, the auditor", "R10": "`no_unoffered_promise`",
         "R11": "`reason_given`", "R12": "`owner.changed` handler, stop flag in `World.call`", "R13": "tier `wait` on `place_order`"}
L += [f"| {x['id']} | {x['text']} | {x['scope']} | {x['owner']} | {WHERE[x['id']]} |" for x in o["rules"]]
L += ["", "## Rules nobody wrote down", "", "Three more rules live only in the heads of the owner's people. The research agent asks for them at the start of a run, before the first message goes out, and code turns their numbers into limits on the product entry.", "",
      "| Rule | Known by | Becomes |", "|---|---|---|", "| One pilot start a week, none in week 3 because of a release freeze | Dawit Alemu | `capacity.starts_per_week`, `capacity.closed_weeks`, check `start_week_open` |",
      "| A team that handles health data needs a finished call with the owner before a pilot | Dawit Alemu | `capacity.call_first_for`, check `prerequisites_met` |", "| No discount above 10%, and the request names lead, product, percentage and net price | Noor Haddad | `approvals.max_discount_pct`, check `discount_within_limit` |", "",
      "## How a rule changes", "", "The owner sends `owner.changed`. Code writes the new value and a numbered rule (C1, C2 and so on) into the registry with its source and time, before any other step runs. The files in this repository stay as they were: a run keeps its changes in its own `state.db`, so each message can name the version it used."]
(ROOT / "RULES.md").write_text("\n".join(L) + "\n")

# CONTEXT.md: the hand-written text stays, the table between the markers comes from the agent records
WHAT = {"offer": "products, prices, evidence, limits, objections", "guidance": "rules, also those learned from the owner's people", "team": "people, stage, facts with source and date", "commitments": "promises, quoted prices, limits agreed",
        "slots": "open call times", "thread": "mail with this team: last four whole, older ones one line each", "event": "the new message, marked as from outside", "task": "why the agent was woken", "price_capacity": "price and open weeks",
        "orders": "quotes, approvals, calls, orders", "goal": "goal, measure, day", "pipeline": "one row for each team", "lessons": "what the forecast taught", "open_work": "due follow-ups, waiting approvals", "owner_rules": "the owner's numbered rules"}
BASE = yaml.safe_load((ROOT / "registry/agents/_base.yaml").read_text())["kept_out"]
L = ["| Agent | What it sees, in this order (token budget) | May write to memory | Kept out |", "|---|---|---|---|"]
for a in sorted(r.agents.values(), key=lambda a: a["id"]):
    L.append(f"| {a['id']} | {', '.join(f'{c['source']} ({c['max_tokens']:,})' for c in a['context'])} | {', '.join(a['memory']['writes']) or 'nothing'} | {'; '.join(x for x in a['kept_out'] if x not in BASE)} |")
L += ["", "| Block | What is in it |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(WHAT.items()) if any(c["source"] == k for a in r.agents.values() for c in a["context"])]
page = ROOT / "CONTEXT.md"
if page.exists():
    head, rest = page.read_text().split("<!-- agents -->")
    page.write_text(head + "<!-- agents -->\n" + "\n".join(L) + "\n<!-- /agents -->" + rest.split("<!-- /agents -->")[1])
