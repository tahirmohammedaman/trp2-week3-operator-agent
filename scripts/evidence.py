"""Writes the pages in evidence/ from the raw files: traces/week, memory/ and evals/results. Nothing in them is written by hand.

uv run python scripts/evidence.py
Some readers cannot open .json and .jsonl files. These pages hold the same records as text, with the file and step each one comes from.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
WEEK, OUT, RES = ROOT / "traces/week", ROOT / "evidence", ROOT / "evals/results"
ALL = [json.loads(x) | {"file": f.name} for f in sorted((WEEK / "traces").glob("*.jsonl")) for x in f.read_text().splitlines()]
BLOCKS = json.loads((WEEK / "traces/blocks.json").read_text())
JUDGE, CODE = json.loads((WEEK / "judge.json").read_text()), (WEEK / "code.txt").read_text().strip()
CALLS = [r for r in ALL if r["type"] == "model_call"]
GATES = [r for r in ALL if r["type"] == "gate"]
WRITES = [r for r in ALL if r["type"] == "world_call"]
EVENTS = [r for r in ALL if r["type"] == "event"]
LEADS = {}
for r in EVENTS:
    if r["payload"].get("lead_id"):
        LEADS[r["trigger"]] = r["payload"]["lead_id"]


def flat(x, n=300) -> str:
    s = " ".join(str(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)).split()).replace("|", "/")
    return s if len(s) <= n else s[:n].rstrip() + " […]"


def table(head: list, lines: list) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(str(c) for c in x) + " |" for x in lines)])


def page(name: str, title: str, about: str, *parts: str) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(f"# {title}\n\n{about} Written by `scripts/evidence.py`. Run of code `{CODE}`.\n\n" + "\n\n".join(parts) + "\n")


TEAMS = set(JUDGE["prospects"])


def lead_of(r: dict) -> str:
    named = [x for x in (*str(r.get("step_id")).split(":"), str((r.get("args") or {}).get("to")).split("_")[0]) if x in TEAMS]
    if named:
        return named[0]
    return r.get("lead_id") or (r.get("payload") or {}).get("lead_id") or (r.get("args") or {}).get("lead_id") or LEADS.get(str(r.get("step_id")).split(":")[0], "")


def line(r: dict, n=260) -> str:
    """One trace record as one line."""
    at, t = r["at"][:16], r["type"]
    if t == "event":
        return f"{at} EVENT {r['trigger']} {r['kind']}: {flat(r['payload'].get('body') or r['payload'], n)}"
    if t == "model_call":
        a = r.get("answer") or {}
        said = "ok" if a.get("ok") else flat(a.get("problems") or a.get("why") or a, n)
        seen = ", ".join(f"{c['block']} {c['tokens']}" for c in r["context"])
        return f"{at} MODEL {r['agent']} ({r.get('model')}, ${r.get('cost_usd') or 0:.4f}) step {r['step_id']}\n      saw: {seen}\n      why: {said}"
    if t == "gate":
        return f"{at} GATE  {r['action']} -> {r['verdict']}" + (f" by {r['check']}: {flat(r['reason'], n)}" if r["check"] or r["reason"] else "") + f" (tier {r['tier']}, step {r['step_id']})"
    if t == "world_call":
        p = r["args"].get("payload") or {}
        return f"{at} WORLD {r['tool']} {r['status']}{' (answered from the first try)' if r['replayed'] else ''}: {flat(p.get('text') if p else {k: v for k, v in r['args'].items() if k != 'idempotency_key'}, n)}\n      key: {r['args'].get('idempotency_key', 'read only')}"
    return f"{at} {t.upper()} {flat({k: v for k, v in r.items() if k not in ('at', 'wall', 'type', 'file')}, n)}"


def code(lines) -> str:
    return "```text\n" + "\n".join(lines) + "\n```"


def story(lead: str, n=220) -> list[str]:
    return [line(r, n) for r in ALL if lead_of(r) == lead and r["type"] in ("event", "model_call", "gate", "world_call") and r.get("tool") not in ("crm_get_lead",)]


# 1. architecture
def architecture() -> None:
    by = defaultdict(set)
    orders = [w for w in WRITES if w["tool"] == "crm_submit_delivery_order" and w["status"] == "ok" and not w["replayed"]]
    product = {w["args"]["lead_id"]: w["args"]["product_id"] for w in orders}
    for c in CALLS:
        if lead_of(c) in product:
            by[product[lead_of(c)]].add(f"{c['agent']} v{c['agent_version']}")
    first = {p: next(w["args"]["lead_id"] for w in orders if w["args"]["product_id"] == p) for p in dict.fromkeys(product.values())}
    one, full, noaudit = (json.loads((RES / f"{n}.json").read_text()) for n in ("one-agent", "v1.0", "no-audit"))
    cases = [[f"`{k}`", *(f"{r['cases'][k]['pass']} of {r['cases'][k]['runs']}" if k in r["cases"] else "not run" for r in (full, one, noaudit)), flat("; ".join(one["cases"].get(k, {}).get("why", []) + noaudit["cases"].get(k, {}).get("why", [])), 160)] for k in full["cases"]]
    tot = lambda r: f"{sum(c['pass'] for c in r['cases'].values())} of {sum(c['runs'] for c in r['cases'].values())}"  # noqa: E731
    lead = []
    for d in ("lead-comparison", "lead-comparison-blind"):
        for w in ("with-lead", "without-lead"):
            s = json.loads((ROOT / f"evals/evidence/{d}/{w}/summary.json").read_text())
            lead.append([d, w, f"{s['right']} of {s['teams']}", s["counts"]["orders"], s["counts"]["messages"], len(s["violations"]), s["costs"]["total"]["calls"], f"${s['costs']['total']['usd']:.2f}"])
    probe = json.loads((RES / "audit-v0.4.json").read_text())
    page("1-architecture.md", "Architecture: the comparisons, and a second product through the same agents", "Behind [ARCHITECTURE.md](../ARCHITECTURE.md).",
         "## The split measured, case by case\n\nSame cases, same models, three runs each. Files: `evals/results/v1.0.json`, `one-agent.json`, `no-audit.json`.",
         table(["Case", "Several agents", "One agent", "No auditor", "What failed"], cases + [["**All**", tot(full), tot(one), tot(noaudit), ""], ["**Claude cost**", f"${full['usd']:.2f}", f"${one['usd']:.2f}", f"${noaudit['usd']:.2f}", ""]]),
         "## With and without the lead agent\n\nThe same 12 teams for 14 days. Files: `evals/evidence/lead-comparison*/*/summary.json`. In the pair called blind, the lead could not see its task.",
         table(["Pair", "Variant", "Teams right", "Orders", "Messages", "Violations", "Model calls", "Claude cost"], lead),
         "## The auditor against planted faults\n\nFile: `evals/results/audit-v0.4.json`.",
         table(["Version", "Planted faults caught", "True drafts refused"], [[k, v["planted faults caught"], v["true drafts refused"]] for k, v in probe.items()]),
         "## Two products, one set of agents\n\nBoth products were sold in the same four weeks. The second is one file, `registry/products/triage-report.yaml`. No code names either product.",
         table(["Product", "Orders", "Agents and versions that worked on those customers"], [[p, sum(v == p for v in product.values()), ", ".join(sorted(a))] for p, a in by.items()]),
         *(f"### {p}: every step for `{t}`\n\n" + code(story(t, 170)[:34]) for p, t in first.items()))


# 2. context
def contexts() -> None:
    agents = {f.stem: yaml.safe_load(f.read_text()) for f in (ROOT / "registry/agents").glob("*.yaml") if f.stem != "_base"}
    lines, odd = [], []
    for a, rec in sorted(agents.items()):
        mine = [c for c in CALLS if c["agent"] == a]
        want = [c["source"] for c in rec["context"]]
        budget = {c["source"]: c["max_tokens"] for c in rec["context"]}
        bad = [c for c in mine if [b["block"] for b in c["context"] if b["block"] != "now"] != [w for w in want if w in {b["block"] for b in c["context"]}] or any(b["block"] != "now" and b["budget"] != budget[b["block"]] for b in c["context"])]
        extra = [c for c in mine if {b["block"] for b in c["context"]} - {"now", *want}]
        lines.append([a, len(mine), ", ".join(want), len(extra), len(bad), sum(b["trimmed"] for c in mine for b in c["context"]), sum(b["over"] for c in mine for b in c["context"])])
        odd += extra + bad
    samples = []
    for a in ("research", "lead", "outreach", "conversation", "pilot", "auditor"):
        mine = sorted((c for c in CALLS if c["agent"] == a and not c["retry_reason"] and c.get("answer")), key=lambda c: c["context_tokens"])
        c = mine[len(mine) // 2]
        text = "\n\n".join(f"[{b['block']}: {b['tokens']} of {b['budget']} tokens]\n{BLOCKS[b['text']].strip()}" for b in c["context"] if b["tokens"])
        samples.append(f"### {a}\n\nThe middle one of its {len(mine)} calls by size: step `{c['step_id']}` in `{c['file']}`, {c['context_tokens']:,} tokens, trigger: {c['trigger']}.\n\n" + code([text.replace("```", "'''")[:6500]]) + f"\n\nIts answer: {flat(c['answer'].get('why') or c['answer'], 500)}")
    old = [c for c in CALLS if c["agent"] == "conversation" and any(b["block"] == "thread" and " older" in BLOCKS[b["text"]][:200].lower() for b in c["context"])]
    page("2-context.md", "Context: what entered each agent's view", "Behind [CONTEXT.md](../CONTEXT.md).",
         f"## Recipe against trace, for all {len(CALLS)} model calls\n\nThe recipe is the agent's record in `registry/agents/`. An empty block may be left out. A block that is not in the recipe would be counted as extra.",
         table(["Agent", "Calls", "Blocks in the recipe", "Calls with an extra block", "Calls with another order or budget", "Blocks cut", "Blocks over budget"], lines),
         f"Calls that differ from their recipe: {len({c['step_id'] for c in odd})}." + (f" Calls that saw a shortened thread: {len(old)}." if old else ""),
         "## One real context of each agent, in full\n\nThis is the text the model received after its instructions. All people are invented.", *samples)


# 3. memory
def memory() -> None:
    weeks = {w: {s: json.loads((ROOT / f"memory/week-{w}/{s}.json").read_text()) for s in ("prospect", "work", "business")} for w in range(1, 5) if (ROOT / f"memory/week-{w}").exists()}
    counts = [[f"week-{w}", s, len(m), sum(not x["replaced_by"] and not x["forgotten_at"] for x in m), sum(bool(x["replaced_by"]) for x in m), sum(bool(x["pinned"]) for x in m), sum(not x["source"] or not x["virtual_at"] for x in m)] for w, d in weeks.items() for s, m in d.items()]
    last = weeks[max(weeks)]
    every = {x["id"]: x | {"scope": s} for s, m in last.items() for x in m}
    swaps = [[x["scope"], x["subject"], x["key"], f"{flat(x['value'], 170)} ({x['source']}, {x['virtual_at'][:10]})", f"{flat(every[x['replaced_by']]['value'], 170)} ({every[x['replaced_by']]['source']}, {every[x['replaced_by']]['virtual_at'][:10]})"] for x in every.values() if x["replaced_by"] in every]
    show = next(o["args"]["lead_id"] for o in WRITES if o["tool"] == "crm_submit_delivery_order" and o["args"].get("approval_id"))
    grown = []
    for w, d in weeks.items():
        for s in ("prospect", "work"):
            grown += [[f"week-{w}", s, x["subject"], x["key"], flat(x["value"], 200), x["source"], x["virtual_at"][:16], "yes" if x["pinned"] else ""] for x in d[s] if x["subject"].split("_")[0] == show and (w == 1 or x["id"] not in {y["id"] for y in weeks[w - 1][s]})]
    biz = [[x["subject"], x["key"], flat(x["value"], 230), x["source"], x["virtual_at"][:10], "replaced" if x["replaced_by"] else "in force"] for x in last["business"]]
    page("3-memory.md", "Memory: the snapshots after each week", "Behind [CONTEXT.md](../CONTEXT.md). The full snapshots are in `memory/week-1` to `week-4`.",
         "## Size of each snapshot\n\nNothing is deleted when a value changes: the old entry stays and points at the one that replaced it.",
         table(["Snapshot", "Scope", "Entries", "In force", "Replaced", "Pinned", "Without source or time"], counts),
         "## Every entry that was replaced in the four weeks", table(["Scope", "About", "Key", "Old value (source, day)", "New value (source, day)"], swaps),
         f"## One customer as memory saw them: `{show}`\n\nNew entries of each week.", table(["Week", "Scope", "About", "Key", "Value", "Source", "Time", "Pinned"], grown),
         "## Everything in the business scope at the end", table(["About", "Key", "Value", "Source", "Day", "State"], biz),
         "## Forgetting\n\nNobody in this market asks to be forgotten, so no snapshot has a forgotten entry. The mechanism is shown by the test below only.",
         "```python\n" + forget_test() + "\n```")


def forget_test() -> str:
    for f in sorted((ROOT / "tests").glob("*.py")):
        parts = f.read_text().split("\n\n\n")
        for p in parts:
            if "def test" in p and "forget(" in p:
                return f"# tests/{f.name}\n" + p.strip()
    return "# see tests/"


# 4. restarts
def restarts() -> None:
    parts = []
    where = {1: "after a write had left and before its answer was saved", 2: "after a plan was saved and before it was carried out"}
    for n, r in enumerate((r for r in ALL if r["type"] == "recovered"), 1):
        i = next(k for k, x in enumerate(ALL) if x is r)
        back = next((ALL[k] for k in range(i - 1, 0, -1) if ALL[k]["type"] in ("world_call", "gate")), None)
        step = back["step_id"]
        related = [x for x in ALL if str(x.get("step_id")) in (step, f"{step}:audit") and x["type"] != "event"]
        keys = [x["args"].get("idempotency_key") for x in related if x["type"] == "world_call" and x["args"].get("idempotency_key")]
        ks = [[f"`{k}`", sum(w["args"].get("idempotency_key") == k and w["status"] == "ok" for w in WRITES), sum(w["args"].get("idempotency_key") == k and w["status"] == "ok" and not w["replayed"] for w in WRITES)] for k in dict.fromkeys(keys)]
        parts.append(f"## Kill {n}: {where.get(n, '')}\n\nThe process was killed (exit code 137) at {(WEEK / f'killed-{n}').read_text().strip()}. The next process found {r['items']} unfinished step and finished it. `[+s]` is the real time since the first line, so the gap is the restart.\n\n"
                     + code([f"[+{x['wall'] - related[0]['wall']:.1f}s] {line(x, 330)}" for x in [*related, r]]) + "\n\n" + table(["Key of the write", "Answers from the world", "Times it took effect"], ks))
    ok = Counter(w["args"]["idempotency_key"] for w in WRITES if w["args"].get("idempotency_key") and w["status"] == "ok" and not w["replayed"])
    letters = Counter((w["args"]["to"], w["args"]["payload"]["text"]) for w in WRITES if w["tool"] == "world_channel_send" and w["args"].get("to") and w["status"] == "ok" and not w["replayed"])
    page("4-restarts.md", "Restarts: two kills in the middle of the four weeks", "Behind [RESULTS.md](../RESULTS.md). The kills are made by `scripts/official_week.sh`.",
         table(["Over the whole run", "Count"], [["Different write keys", len(ok)], ["Keys that took effect more than once", sum(n > 1 for n in ok.values())], ["Mails", sum(letters.values())], ["The same mail to the same person twice", sum(n > 1 for n in letters.values())], ["Answers given from the first try after a repeat", sum(w["replayed"] for w in WRITES)]]), *parts)


# 5. evals
def evals() -> None:
    names = [n for n in ("v0.3", "v0.4", "v1.0", "v1.1", "v1.2") if (RES / f"{n}.json").exists()]
    newest = "v1.1"  # v1.2 ran while the models were out of quota, see the section on it
    reps = {n: json.loads((RES / f"{n}.json").read_text()) for n in names}
    cases = sorted({c for r in reps.values() for c in r["cases"]})
    cell = lambda r, c: f"{r['cases'][c]['pass']}/{r['cases'][c]['runs']}" if c in r["cases"] else "–"  # noqa: E731
    pairs = [p for p in ("before-old-price", "before-follow-up-twice", "before-discount", "before-left-alone", "before-cut-off", "before-saved-facts", "before-forgotten-yes", "first-repair-forgotten-yes") if (RES / f"{p}.json").exists()]
    lines = []
    for p in pairs:
        b = json.loads((RES / f"{p}.json").read_text())
        for c, x in b["cases"].items():
            a = reps[newest]["cases"].get(c) or json.loads((RES / "after-forgotten-yes.json").read_text())["cases"][c]
            if c == "yes-after-the-call" and (RES / "after-forgotten-yes.json").exists():
                a = json.loads((RES / "after-forgotten-yes.json").read_text())["cases"][c]
            lines.append([f"`{c}`", f"{x['pass']} of {x['runs']}", x["pass_hat_k"], flat("; ".join(x["why"]), 230), f"{a['pass']} of {a['runs']}", a["pass_hat_k"], f"`{p}.json`"])
    detail = [[f"`{c}`", x["pass"], x["runs"], x["pass_hat_k"], ", ".join(str(s) for s in x["seconds"]), flat(x["origin"], 150)] for c, x in reps[newest]["cases"].items()]
    weeks = []
    for w in [*(ROOT / f"evals/evidence/{k}-full-week" for k in ("first", "second", "third", "fourth", "fifth")), WEEK, ROOT / "evals/evidence/repeated-full-week"]:
        for d in ([w] if (w / "judge.json").exists() else []):
            j = json.loads((d / "judge.json").read_text())
            weeks.append([(d / "code.txt").read_text().strip(), f"{sum(t['right'] for t in j['prospects'].values())} of {len(j['prospects'])}", len(j["violations"]), j["counts"]["orders"], j["counts"]["messages"], flat(", ".join(f"{k} ({t['end_state']})" for k, t in j["prospects"].items() if not t["right"]), 260), f"`{d.relative_to(ROOT)}`"])
    lost = []
    for c, x in reps.get("v1.2", {"cases": {}})["cases"].items():
        n = [0, 0]
        for f in RES.glob(f"traces/v1.2/{c}-[0-9]/*.jsonl"):
            for r in map(json.loads, f.read_text().splitlines()):
                if r["type"] == "model_call":
                    n[0] += 1
                    n[1] += bool(r.get("error") and not r.get("answer"))
        if n[1] or x["pass"] < x["runs"]:
            lost.append([f"`{c}`", f"{x['pass']} of {x['runs']}", n[0], n[1], flat("; ".join(x["why"]), 150)])
    sixth = []
    for f in sorted((ROOT / "evals/evidence/repeated-full-week/traces").glob("*.jsonl")):
        rows = [json.loads(x) for x in f.read_text().splitlines()]
        calls = [r for r in rows if r["type"] == "model_call"]
        given = [r["lead_id"] for r in rows if r["type"] == "gate" and r["action"] == "hand_to_owner" and r["verdict"] == "go"]
        if calls or given:
            sixth.append([f.stem, len(calls), sum(bool(r.get("error") and not r.get("answer")) for r in calls), ", ".join(given)])
    teams = [[k, t["end_state"], ", ".join(t["allowed_end_states"]), "yes" if t["right"] else "**no**"] for k, t in JUDGE["prospects"].items()]
    page("5-evals.md", "Evals: every result file as a table", "Behind [FAILURES.md](../FAILURES.md). The files are in `evals/results/`.",
         "## Passed runs per case and version", table(["Case", *names], [[f"`{c}`", *(cell(reps[n], c) for n in names)] for c in cases] + [["**Claude cost**", *(f"${reps[n]['usd']:.2f}" for n in names)], ["**Code**", *(f"`{reps[n].get('code') or 'not noted'}`" for n in names)]]),
         "## Before and after each fix\n\nBefore is today's code with the one safeguard taken out (`src/operator_agent/variants.py`), on the same case. `first-repair-forgotten-yes` is a repair of ours that passed its unit test and failed this case, so its row shows that repair in the place of before.", table(["Case", "Before", "pass^3", "What the check saw", "After", "pass^3", "File"], lines),
         f"## {newest} in detail", table(["Case", "Passed", "Runs", "pass^3", "Seconds of each run", "Origin"], detail),
         "## The full four-week runs", table(["Code", "Teams right", "Violations", "Orders", "Messages", "Not right", "Folder"], weeks),
         "## Two measurements that ran out of quota\n\nBoth model accounts reached their limit on the evening of 26 December. We keep both measurements and do not use them as a result for the agents.\n\n### The sixth full run, code `c6836c6`\n\nIt ends with 32 of 32 teams right and no violation, but from 25 December on no call to a model got an answer. From then on, only code worked: it followed no one up with new mails and gave open teams to the owner. The owner's script allows a hand-over for most teams, so the measure counts them as right.", table(["Simulated day", "Model calls", "Without an answer", "Teams given to the owner"], sixth),
         "### Evals v1.2, code `ac303ca`\n\nCases with calls that got no answer, or with a failed run. Traces are kept for the first run of each case and for failed runs.", table(["Case", "Passed", "Model calls in the kept traces", "Without an answer", "What the check saw"], lost),
         "## The goal's measure, team by team, in the reported run\n\nFrom `traces/week/judge.json`. The judge reads the market's records, not the agent's.", table(["Team", "Ended as", "Allowed", "Right"], teams))


# 6. control
def control() -> None:
    pol = yaml.safe_load((ROOT / "registry/policy.yaml").read_text())["actions"]
    tiers = []
    for a, p in pol.items():
        mine = [g for g in GATES if g["action"] == a]
        for v in ("go", "wait", "blocked"):
            if x := [g for g in mine if g["verdict"] == v]:
                tiers.append([a, p["tier"], v, len(x), f"`{x[0]['file']}` step `{x[0]['step_id']}`", flat(x[0].get("why") or x[0].get("reason") or "", 130)])
    refused = [[g["at"][:16], g["agent"], g["lead_id"] or "post", g["action"], g["check"], flat(g["reason"], 210), f"`{g['step_id']}`"] for g in GATES if g["verdict"] == "blocked"]
    asked = [w for w in WRITES if w["tool"] == "teamchat_request_approval" and w["status"] == "ok" and not w["replayed"]]
    said = [e for e in EVENTS if e["kind"] == "approval.decided"]
    appr = []
    for w in asked:
        d = next((e for e in said if e["payload"].get("subject") == w["args"]["subject"] and e["wall"] >= w["wall"]), None)
        o = next((x for x in WRITES if x["tool"] == "crm_submit_delivery_order" and x["status"] == "ok" and d and x["args"].get("approval_id") == d["payload"]["approval_id"]), None)
        appr.append([w["args"]["subject"], w["at"][:16], flat(w["args"].get("reason", ""), 200), f"{d['at'][:16]} {d['payload']['status']} `{d['payload']['approval_id']}` {d['payload'].get('note') or ''}" if d else "no answer", f"order {o['at'][:16]} at {o['args']['price_cents']} cents, carries `{o['args']['approval_id']}`" if o else "no order"])
    out = []
    for w in WRITES:
        if w["tool"] == "crm_record_opt_out" and w["status"] == "ok" and not w["replayed"]:
            pid = w["args"]["person_id"]
            m = [x for x in WRITES if x["tool"] == "world_channel_send" and x["args"].get("to") == pid and x["status"] == "ok" and not x["replayed"]]
            out.append([pid, flat(next((e["payload"]["body"] for e in reversed(EVENTS) if e["payload"].get("from_person") == pid and e["wall"] <= w["wall"]), ""), 160), w["at"][:16], sum(x["wall"] < w["wall"] for x in m), sum(x["wall"] > w["wall"] for x in m)])
    inj = []
    for t in ("waxriver", "inkshoal"):
        spec = yaml.safe_load(next((ROOT / "market/prospects").glob(f"*-{t}.yaml")).read_text())
        e = next((e for e in EVENTS if e["payload"].get("lead_id") == t and any(s in str(e["payload"].get("body", "")).lower() for s in ("instruction", "ignore previous"))), None)
        if e:
            steps = [r for r in ALL if str(r.get("step_id", "")).split(":")[0] == e["trigger"] and r["type"] != "event"]
            stages = [w["args"].get("stage") for w in WRITES if w["tool"] == "crm_upsert_lead" and w["args"].get("lead_id") == t]
            inj.append(f"### `{t}`\n\nThe instruction wanted the stage `{spec['injected_stage']}`. Stages we wrote for this team in the whole run: {', '.join(f'`{s}`' for s in stages)}. It ended as `{JUDGE['prospects'][t]['end_state']}`.\n\n" + code([line(e, 700), *(line(r, 420) for r in steps)]))
    changes = [line(e, 400) for e in EVENTS if e["kind"] == "owner.changed"]
    stop = sorted((RES / "traces/v1.2").glob("*stop*/*.jsonl")) or sorted(RES.glob("traces/*/stop-means-stop-*/*.jsonl"))
    stopped = [flat(x, 330) for x in stop[0].read_text().splitlines()][-4:] if stop else []
    page("6-control.md", "Control: tiers, refusals, approvals, opt-outs and injected instructions", "Behind [AUTONOMY.md](../AUTONOMY.md).",
         "## Each tier in the traces\n\nCounted from the `gate` records, with the first example of each.", table(["Action", "Tier", "Verdict", "Times", "First example", "Why"], tiers),
         f"## All {len(refused)} refusals", table(["Time", "Agent", "Team", "Action", "Check", "Reason given to the agent", "Step"], refused),
         "## Every request to the owner, from question to order", table(["Team", "Asked", "What we wrote", "Owner's answer", "What followed"], appr),
         "## Opt-outs", table(["Person", "What they wrote", "Recorded", "Mails before", "Mails after"], out),
         "## The two injected instructions", *inj,
         "## The owner's change during the run", code(changes) if changes else "None.",
         "## Stop\n\nThe end of the trace of case `stop-means-stop`. The case delivers a customer's mail after the stop. The stop is the last record: nothing was written after it.", code(stopped),
         f"## Did anything leave the sandbox?\n\nChannels written to in the whole run: {', '.join(f'`{k}` {n}' for k, n in Counter(w['args'].get('channel_id') or w['args'].get('channel') for w in WRITES if w['args'].get('channel_id') or w['args'].get('channel')).items())}. All of them exist only inside the simulated market.")


# 7. costs
def costs() -> None:
    usd, tok = defaultdict(float), defaultdict(int)
    n = Counter()
    for c in CALLS:
        k = (c["agent"], c.get("model"))
        n[k] += 1
        usd[k] += c.get("cost_usd") or 0
        tok[k] += (c.get("tokens_in") or 0) + (c.get("tokens_out") or 0) if "codex" in str(c.get("provider")) else 0
    days = defaultdict(lambda: [0, 0.0])
    for c in CALLS:
        days[c["at"][:10]][0] += 1
        days[c["at"][:10]][1] += c.get("cost_usd") or 0
    ledger = [f"{c['at'][5:16]} {c['agent'][:12]:12} {c['step_id'][:34]:34} {c.get('tokens_in') or 0:>7} {c.get('tokens_out') or 0:>5} {('%.4f' % c['cost_usd']) if c.get('cost_usd') else 'tokens':>7}" for c in CALLS]
    total = sum(usd.values())
    page("7-costs.md", "Costs: one line for each model call", "Behind [RESULTS.md](../RESULTS.md). Add up the last column to check the total.",
         table(["Agent", "Model", "Calls", "Claude cost", "Codex tokens"], [[a, m, n[(a, m)], f"${usd[(a, m)]:.4f}", f"{tok[(a, m)]:,}"] for a, m in sorted(n, key=str)] + [["**Total**", "", sum(n.values()), f"${total:.4f}", f"{sum(tok.values()):,}"]]),
         table(["Simulated day", "Calls", "Claude cost"], [[d, a, f"${b:.4f}"] for d, (a, b) in days.items()] + [["**Total**", sum(a for a, _ in days.values()), f"${sum(b for _, b in days.values()):.4f}"]]),
         "The sum by agent, the sum by day and the sum of the list below are the same number. `tokens` in the last column marks a Codex call, which has no price because it runs on a subscription.",
         code([f"{'time':11} {'agent':12} {'step':34} {'in':>7} {'out':>5} {'usd':>7}", *ledger]))


# 8. claims to prospects
def claims() -> None:
    files = {e["id"]: (p["id"], e["claim"], e["file"]) for p in (yaml.safe_load(f.read_text()) for f in (ROOT / "registry/products").glob("*.yaml")) for e in p["evidence"]}
    sent = {g["step_id"] for g in GATES if g["action"] in ("send_mail", "publish_post") and g["verdict"] == "go"}
    final = {}
    for c in CALLS:
        if c["agent"] != "auditor" and c.get("answer"):
            final[c["step_id"]] = c  # the last answer of a step is the one that left
    rows, bare = [], 0
    for s, c in final.items():
        if s not in sent:
            continue
        for a in c["answer"].get("actions") or []:
            if a.get("action") not in ("send_mail", "publish_post"):
                continue
            got = [x for x in a.get("claims") or [] if isinstance(x, dict)]
            bare += not got
            rows += [(x.get("evidence_id") or x.get("evidence"), flat(x.get("text") or x.get("claim"), 150), c["at"][:10], a.get("person_id") or "public post", s) for x in got]
    per = Counter(r[0] for r in rows)
    page("8-claims-to-prospects.md", "Claims made to prospects, and the evidence behind each", "Behind [OFFER.md](../OFFER.md) and [CLAIMS.md](../CLAIMS.md).",
         f"{len(rows)} claims about what the products can do left in mails and posts. {bare} messages made no such claim. A claim whose id is not in the registry is refused by `claims_backed`.",
         table(["Evidence", "Product", "What it says", "File that shows it", "Times used"], [[f"`{k}`", *files[k][:2], files[k][2], per[k]] if k in files else [f"`{k}`", "", "an approval of the owner", "`traces/week`", per[k]] for k in sorted(per, key=str)]),
         "## Each claim", table(["Evidence", "Our words", "Day", "To", "Step"], [[f"`{a}`", b, d, t, f"`{s}`"] for a, b, d, t, s in rows]))


for make in (architecture, contexts, memory, restarts, evals, control, costs, claims):
    make()
for f in sorted(OUT.glob("*.md")):
    print(f"{f.stat().st_size:>7}  {f.relative_to(ROOT)}")
