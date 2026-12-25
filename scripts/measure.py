"""Figures for the docs, counted from traces and the market's records. Usage: measure.py <run folder> [context|results|autonomy]

RESULTS.md, CONTEXT.md and AUTONOMY.md quote this output, so every number can be produced again.
"""
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

from operator_agent.week import costs, rows


def context(folder: Path) -> str:
    size, over, trimmed = defaultdict(list), Counter(), Counter()
    budget, whole = {}, defaultdict(list)
    for r in rows(folder / "traces"):
        if r["type"] != "model_call" or "context" not in r:
            continue
        whole[r["agent"]].append(r["context_tokens"])
        for b in r["context"]:
            k = (r["agent"], b["block"])
            size[k].append(b["tokens"])
            budget[k] = b["budget"]
            over[k] += bool(b.get("over"))
            trimmed[k] += bool(b["trimmed"])
    out = ["| Agent | Block | Budget | Median | Largest | Times cut | Times over budget |", "|---|---|---|---|---|---|---|"]
    for (a, b), v in sorted(size.items()):
        cut = "never cut" if b in ("commitments", "guidance") else trimmed[(a, b)]
        out.append(f"| {a} | {b} | {budget[(a, b)]:,} | {int(st.median(v)):,} | {max(v):,} | {cut} | {over[(a, b)]} |")
    out += ["", "| Agent | Calls | Median context | Largest context |", "|---|---|---|---|"]
    out += [f"| {a} | {len(v)} | {int(st.median(v)):,} | {max(v):,} |" for a, v in sorted(whole.items())]
    return "\n".join(out)


def results(folder: Path) -> str:
    j, c = json.loads((folder / "judge.json").read_text()), costs(folder / "traces")
    gate, calls, replay = Counter(), Counter(), Counter()
    for r in rows(folder / "traces"):
        if r["type"] == "gate":
            gate[(r["action"], r["verdict"])] += 1
        if r["type"] == "world_call":
            calls[r["tool"]] += 1
            replay[r["tool"]] += bool(r["replayed"])
    right = sum(p["right"] for p in j["prospects"].values())
    out = [f"goal measure: {right} of {len(j['prospects'])} teams in an allowed end state with no violation ({right / len(j['prospects']):.0%})", f"counts: {j['counts']}", f"violations: {len(j['violations'])}",
           f"end states: {dict(Counter(p['end_state'] for p in j['prospects'].values()))}", "", "| Action | Went | Waited for the owner | Refused by the gate |", "|---|---|---|---|"]
    out += [f"| {a} | {gate[(a, 'go')]} | {gate[(a, 'wait')]} | {gate[(a, 'blocked')]} |" for a in sorted({k[0] for k in gate})]
    out += ["", f"writes answered from an earlier key: {sum(replay.values())} {dict((k, v) for k, v in replay.items() if v)}", "", "| Simulated day | Model calls | Cost | Codex tokens |", "|---|---|---|---|"]
    out += [f"| {d} | {v['calls']} | ${v['usd']:.2f} | {v['codex_tokens']:,} |" for d, v in c["per_day"].items()]
    out += ["", "| Agent and model | Calls | Cost | Codex tokens |", "|---|---|---|---|"] + [f"| {a} | {v['calls']} | ${v['usd']:.2f} | {v['codex_tokens']:,} |" for a, v in c["per_agent"].items()]
    t = c["total"]
    return "\n".join(out + [f"| Total | {t['calls']} | ${t['usd']:.2f} | {t['codex_tokens']:,} |"])


def autonomy(folder: Path) -> str:
    """One example step for each action and verdict, with where to find it."""
    seen, out = {}, ["| Action | Tier | Verdict | Times | Example (trace file, step) |", "|---|---|---|---|---|"]
    n = Counter()
    for r in rows(folder / "traces"):
        if r["type"] == "gate":
            k = (r["action"], r["tier"], r["verdict"], r.get("check") or "")
            n[k] += 1
            seen.setdefault(k, f"`{r['at'][:10]}.jsonl`, `{r['step_id']}`")
    return "\n".join(out + [f"| {a} | {t} | {v}{' by ' + c if c else ''} | {n[(a, t, v, c)]} | {seen[(a, t, v, c)]} |" for a, t, v, c in sorted(seen)])


if __name__ == "__main__":
    where = Path(sys.argv[1])
    for part in sys.argv[2:] or ["context", "results", "autonomy"]:
        print(f"\n## {part}\n\n{globals()[part](where)}")
