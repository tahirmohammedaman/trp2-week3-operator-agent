"""Figures for the docs, counted from traces and the market's records. Usage: measure.py <run folder> [context|results|autonomy|choices], or measure.py evals <version>, or measure.py splits <version>...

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


RES = Path(__file__).parents[1] / "evals/results"


def evals(name: str) -> str:
    """Each safeguard: its case with the safeguard taken out, and with it. Then every case of the named version."""
    now = json.loads((RES / f"{name}.json").read_text())["cases"]
    p = lambda t: f"{t['pass']} of {t['runs']}, {(t['pass'] / t['runs']) ** 3:.2f}"  # noqa: E731
    out = [f"| Case | Without the safeguard: passed, pass^3 | What happened | With it: passed, pass^3 | Result files |", "|---|---|---|---|---|"]
    for f in sorted(RES.glob("before-*.json")):
        for c, t in json.loads(f.read_text())["cases"].items():
            why = "; ".join(t["why"])[:110].replace("|", "/")
            with_it, where = now.get(c), name
            if with_it is None:  # a case newer than the named version has its own file
                where = f.stem.replace("before-", "after-")
                with_it = json.loads((RES / f"{where}.json").read_text())["cases"][c]
            out.append(f"| `{c}` | {p(t)} | {why} | {p(with_it)} | [`{f.stem}`](evals/results/{f.name}), [`{where}`](evals/results/{where}.json) |")
    out += ["", f"All {len(now)} cases in {name}:", "", "| Case | Passed | pass^3 | Origin |", "|---|---|---|---|"]
    return "\n".join(out + [f"| `{c}` | {t['pass']} of {t['runs']} | {(t['pass'] / t['runs']) ** 3:.2f} | {t['origin']} |" for c, t in sorted(now.items())])


def splits(*names: str) -> str:
    """Whole versions side by side: how many runs passed, how many cases passed every time, what it cost."""
    out = ["| Version | Runs passed | Cases that passed every run | Model cost (Claude calls) |", "|---|---|---|---|"]
    for n in names:
        d = json.loads((RES / f"{n}.json").read_text())
        out.append(f"| {n} | {sum(t['pass'] for t in d['cases'].values())} of {sum(t['runs'] for t in d['cases'].values())} | {d['solid']} of {d['of']} | ${d['usd']:.2f} |")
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


def choices(folder: Path) -> str:
    """What research, and the work done by code alone, saved in this run."""
    every = list(rows(folder / "traces"))
    calls = [r for r in every if r["type"] == "model_call" and r.get("model")]
    read = [r for r in calls if r["agent"] == "research"]
    block = [b["tokens"] for r in calls for b in r["context"] if b["block"] == "offer"]
    pages = sum(r["context_tokens"] for r in read)
    asked = {str(r.get("step_id") or "").split(":")[0] for r in calls}
    events = [r for r in every if r["type"] == "event"]
    alone = Counter(r["kind"] for r in events if r["trigger"] not in asked)
    stopped = Counter(r["check"] for r in every if r["type"] == "gate" and r["verdict"] == "blocked")
    return (f"research: {len(read)} calls, ${sum(r.get('cost_usd') or 0 for r in read):.2f}, read {pages:,} tokens of pages and answers. The offer block made from them is {st.mean(block):.0f} tokens and went into {len(block)} calls. "
            f"With the pages instead of the block, those calls would have read {(pages - st.mean(block)) * len(block):,.0f} tokens more (a calculation, not a run).\n"
            f"code alone: {sum(alone.values())} of {len(events)} events needed no model {dict(alone)}. The gate stopped {sum(stopped.values())} actions {dict(stopped)}")


if __name__ == "__main__":
    if sys.argv[1] in ("evals", "splits"):
        print(globals()[sys.argv[1]](*sys.argv[2:]))
        raise SystemExit
    where = Path(sys.argv[1])
    for part in sys.argv[2:] or ["context", "results", "autonomy"]:
        print(f"\n## {part}\n\n{globals()[part](where)}")
