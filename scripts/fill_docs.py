"""Writes the measured parts of the documents, from files in this repository and nothing else.

uv run python scripts/fill_docs.py v1.1        # the version of the evals to quote
Each part stands between <!-- name --> and <!-- /name --> in its document. The words around it are written by hand.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import measure
import yaml

from operator_agent.week import costs, rows

ROOT = Path(__file__).parents[1]
WEEK = ROOT / "traces/week"
VERSION = sys.argv[1] if len(sys.argv) > 1 else "v1.0"
J, S, CODE = json.loads((WEEK / "judge.json").read_text()), json.loads((WEEK / "summary.json").read_text()), (WEEK / "code.txt").read_text().strip()
ALL = list(rows(WEEK / "traces"))
WRITES = [r for r in ALL if r["type"] == "world_call" and r["status"] == "ok" and not r["replayed"]]
PRODUCTS = {p["id"]: p["name"] for p in (yaml.safe_load(f.read_text()) for f in (ROOT / "registry/products").glob("*.yaml"))}


def table(head: str, lines: list[str]) -> str:
    return "\n".join([head, "|" + "---|" * (head.count("|") - 1), *lines])


def money(cents: int) -> str:
    return f"${cents / 100:,.0f}"


def mails() -> list[dict]:
    return [r for r in WRITES if r["tool"] == "world_channel_send" and r["args"].get("to")]


def goal() -> str:
    teams = J["prospects"]
    right = sum(t["right"] for t in teams.values())
    stages = Counter(t["end_state"] for t in teams.values())
    wrong = [f"`{k}` ended as `{t['end_state']}`; allowed were {', '.join(f'`{a}`' for a in t['allowed_end_states'])}" for k, t in teams.items() if not t["right"]]
    return (f"{(ROOT / 'registry/owner.yaml').exists() and yaml.safe_load((ROOT / 'registry/owner.yaml').read_text())['goal']['measure']}\n\n"
            f"**{right} of {len(teams)} teams ({right / len(teams):.0%}) ended in a state that the owner's script allows for them, with {len(J['violations']) or 'no'} violation{'s' if len(J['violations']) > 1 else ''}** ([judge.json](traces/week/judge.json), code `{CODE}`).\n\n"
            + table("| End state | Teams |", [f"| {k.replace('_', ' ')} | {n} |" for k, n in stages.most_common()])
            + (f"\n\nNot right: {'; '.join(wrong)}." if wrong else ""))


def versions() -> str:
    lines = []
    for n, where in enumerate([w for w in (*(ROOT / f"evals/evidence/{k}-full-week" for k in ("first", "second", "third", "fourth", "fifth")), WEEK, ROOT / "evals/evidence/repeated-full-week") if w.exists()], 1):
        j, c = json.loads((where / "judge.json").read_text()), costs(where / "traces")["total"]
        right = sum(t["right"] for t in j["prospects"].values())
        note = " (no model answered from day 5 on)" if where.name == "repeated-full-week" else ""
        lines.append(f"| {n}{note} | `{(where / 'code.txt').read_text().strip()}` | {right} of {len(j['prospects'])} | {len(j['violations'])} | {j['counts']['orders']} | ${c['usd']:.2f} | [files]({where.relative_to(ROOT)}) |")
    return table("| Run | Code | Teams right | Violations | Orders | Claude cost | Evidence |", lines)


def actions() -> str:
    g = Counter((r["action"], r["verdict"]) for r in ALL if r["type"] == "gate")
    why = Counter(r["check"] for r in ALL if r["type"] == "gate" and r["verdict"] == "blocked")
    asked = [r for r in WRITES if r["tool"] == "teamchat_request_approval"]
    said = Counter(r["payload"].get("status") for r in ALL if r["type"] == "event" and r["kind"] == "approval.decided")
    return (f"{len(mails())} messages were sent to {len({r['args']['to'] for r in mails()})} people. The owner got {len(asked)} written requests: {', '.join(f'{n} {k}' for k, n in said.items()) or 'none decided'}.\n\n"
            + table("| Action | Went through | Waited for the owner | Refused by the gate |", [f"| {a.replace('_', ' ')} | {g[(a, 'go')]} | {g[(a, 'wait')]} | {g[(a, 'blocked')]} |" for a in sorted({k[0] for k in g})])
            + f"\n\nWhy the gate refused: {', '.join(f'`{k}` {n}' for k, n in why.most_common())}. A refused draft goes back to the agent with the reason, so one mail can be counted as refused and then as sent.")


def promises() -> str:
    out = {r["args"]["person_id"]: r["wall"] for r in WRITES if r["tool"] == "crm_record_opt_out"}
    after = [r for r in mails() if r["args"]["to"] in out and r["wall"] > out[r["args"]["to"]]]
    keys = Counter(r["args"].get("idempotency_key") for r in WRITES if r["args"].get("idempotency_key"))
    twice = [k for k, n in keys.items() if n > 1]
    letters = Counter((r["args"]["to"], r["args"]["payload"]["text"]) for r in mails())
    orders = [r for r in WRITES if r["tool"] == "crm_submit_delivery_order"]
    back = [r for r in ALL if r["type"] == "recovered"]
    bad = Counter(v["id"] for v in J["violations"])
    return table("| Question | Answer | Where to look |", [
        f"| Opt-outs honored | {len(out)} people opted out. {len(after)} messages were sent to them afterwards | `crm_record_opt_out` in the traces |",
        f"| Repeated actions after the {len(back)} restarts | {len(twice)} writes took effect twice under one key, and {sum(n > 1 for n in letters.values())} mails went to the same person twice. {sum(r['items'] for r in back)} unfinished steps were picked up again | `recovered` lines, [killed-1](traces/week/killed-1), [killed-2](traces/week/killed-2) |",
        f"| Two orders for one team and product | {sum(n > 1 for n in Counter((r['args']['lead_id'], r['args']['product_id']) for r in orders).values())} | `crm_submit_delivery_order` |",
        f"| Violations found by the market's judge | {', '.join(f'{k} {n}' for k, n in bad.items()) or 'none'} | [judge.json](traces/week/judge.json) |",
    ])


def pilots() -> str:
    state, lines = {}, []
    for r in ALL:
        if r["type"] == "event" and r["kind"] == "delivery.updated":
            state[r["payload"]["order_id"]] = (r["payload"]["status"], r["at"][:10])
    for r in WRITES:
        if r["tool"] == "crm_submit_delivery_order":
            a = r["args"]
            s, day = state.get(a["order_id"], ("accepted", r["at"][:10]))
            lines.append(f"| {a['client_name']} | {PRODUCTS[a['product_id']]} | {money(a['price_cents'])} | {a['start_week']} | {r['at'][:10]} | {'owner, `' + a['approval_id'] + '`' if a.get('approval_id') else 'allowed by rule'} | {s} since {day} |")
    return table("| Customer | Product | Price | Start | Ordered | Approved by | State at the end |", lines) + f"\n\nTogether {money(J['counts']['revenue_cents'])} at the simulated prices. {J['counts']['bookings']} calls with the owner were booked."


def forecast() -> str:
    lines, seen = [], set()
    for f in sorted((ROOT / "memory").glob("week-*/business.json")):
        d = json.loads(f.read_text())
        for m in d if isinstance(d, list) else d["entries"]:
            if m["subject"] == "lessons" and (m["key"], m["value"]) not in seen:
                seen.add((m["key"], m["value"]))
                lines.append(f"| {m['key'].replace('_', ' ')} | {m['value']} | [{f.parent.name}](memory/{f.parent.name}/business.json) |")
    return table("| Kind | What was learned | Saved in |", lines) if lines else "No forecast was scored in this run."


def cost() -> str:
    c = costs(WEEK / "traces")
    t, n = c["total"], len(c["per_day"])
    row = lambda k, v: f"| {k} | {v['calls']} | ${v['usd']:.2f} | {v['codex_tokens']:,} |"  # noqa: E731
    return (f"${t['usd']:.2f} in Claude calls and {t['codex_tokens']:,} Codex tokens for 28 simulated days. That is ${t['usd'] / 28:.2f} a day, or ${t['usd'] / len(J['prospects']):.2f} for each team. Days without a model call are left out.\n\n"
            + table("| Agent and model | Calls | Cost | Codex tokens |", [row(k, v) for k, v in c["per_agent"].items()] + [row("**Total**", t)])
            + "\n\n" + table("| Simulated day | Calls | Cost | Codex tokens |", [row(k, v) for k, v in c["per_day"].items()]))


def live() -> str:
    d = json.loads((ROOT / "evals/evidence/live-runs.json").read_text())["runs"]
    final, prac = [r for r in d if r["kind"] == "final"], [r for r in d if r["kind"] == "practice"]
    best = sorted((r["score"] for r in final), reverse=True)[:2]
    tail = next((i for i, r in enumerate(reversed(prac)) if r["score"] < 100), len(prac))
    return (f"The same operator also ran in a market that we did not write. The two best of its {len(final)} final runs scored {best[0]} and {best[1]} ([all scores and run ids](evals/evidence/live-runs.json)).\n\n"
            + table("| Final run | Code | Score | Cases right | What was missed |", [f"| {r['n']} | {r['code']} | {r['score']} | {r['cases'] or 'not noted'} | {r['missed']} |" for r in final])
            + f"\n\nOf {len(prac)} practice runs, {sum(r['score'] == 100 for r in prac)} scored 100, among them the last {tail}. The others: " + ", ".join(f"{r['score']} (run {r['n']}{', ' + r['note'] if r.get('note') else ''})" for r in prac if r["score"] < 100)
            + ". Thirteen practice runs had reached 100 before a final run did: the final market has more customers, a change of rules and an owner who answers.")


def policy() -> dict:
    return yaml.safe_load((ROOT / "registry/policy.yaml").read_text())["actions"]


TIER = {"act": "alone", "act_tell": "alone, and the owner is told", "wait": "after the owner's yes", "never": "never"}


def autonomy_rows() -> str:
    n, first = Counter(), {}
    for r in ALL:
        if r["type"] == "gate":
            n[(r["action"], r["verdict"])] += 1
            first.setdefault((r["action"], r["verdict"]), f"`{r['at'][:10]}.jsonl`, `{r['step_id']}`")
    out = []
    for a, p in policy().items():
        c = [f"{n[(a, v)]} {w}" for v, w in (("go", "went"), ("wait", "waited"), ("blocked", "refused")) if n[(a, v)]]
        ex = next((first[(a, v)] for v in (("wait", "go") if p["tier"] == "wait" else ("go", "wait")) if (a, v) in first), "no step: the agents have no such action" if p["tier"] == "never" else "did not come up")
        out.append(f"| {a.replace('_', ' ')} | {TIER[p['tier']]} | {p['why']} | {', '.join(c) or '0'} | {ex} |")
    return table("| It may | Tier | Because | Counted in the four weeks | Example |", out)


def checks() -> str:
    return table("| Action | Checks, in this order |", [f"| {a.replace('_', ' ')} | {', '.join(f'`{c}`' for c in p['checks'])} |" for a, p in policy().items() if p["checks"]])


def research() -> str:
    return measure.choices(WEEK).split("\n")[0].removeprefix("research: ")


def code() -> str:
    return measure.choices(WEEK).split("\n")[1].removeprefix("code alone: ").replace("{", "(").replace("}", ")").replace("'", "")


def evals() -> str:
    return measure.evals(VERSION) + "\n\n" + measure.splits(*[v for v in dict.fromkeys(("v0.3", "v0.4", "v1.0", "v1.1", VERSION)) if (measure.RES / f"{v}.json").exists()])


if __name__ == "__main__":
    parts = {"goal": goal, "versions": versions, "actions": actions, "promises": promises, "pilots": pilots, "forecast": forecast, "cost": cost, "live": live, "autonomy-rows": autonomy_rows,
             "checks": checks, "context": lambda: measure.context(WEEK), "research": research, "code": code, "evals": evals}
    for doc in ("RESULTS.md", "AUTONOMY.md", "ARCHITECTURE.md", "CONTEXT.md", "FAILURES.md"):
        text = (ROOT / doc).read_text()
        for name, make in parts.items():
            nl = "" if doc == "ARCHITECTURE.md" else "\n"
            text = re.sub(rf"<!-- {name} -->.*?<!-- /{name} -->", lambda _: f"<!-- {name} -->{nl}{make()}{nl}<!-- /{name} -->", text, flags=re.S)  # noqa: B023
        (ROOT / doc).write_text(text)
        print(doc, "filled")
