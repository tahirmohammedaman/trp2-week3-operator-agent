"""Model calls through the Claude Code and Codex command lines: prompt in, JSON out, no tools, empty folder.

Every call returns its tokens, time and cost. Claude reports a list-price cost. Codex reports tokens only, so its cost
is recorded as null and RESULTS.md counts its tokens instead of inventing a price.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import signal
import tempfile
import time
from dataclasses import dataclass, field


@dataclass
class Answer:
    data: dict
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float | None = None
    seconds: float = 0.0
    tried: list[str] = field(default_factory=list)


class LlmError(Exception):
    pass


class OutOfQuota(LlmError):
    """Every model is out of quota. Not a bad answer: the work waits, and nobody is handed over because of it."""


class Unreachable(OutOfQuota):
    """No model answered in time. Also not a bad answer, so the work waits in the same way."""


_gate: dict[str, asyncio.Semaphore] = {}
_LIMITS = {"claude-cli": int(os.getenv("OPERATOR_CLAUDE_PARALLEL", "5")), "codex-cli": int(os.getenv("OPERATOR_CODEX_PARALLEL", "3")), "stub": 50}
STUB = None  # tests set this to a function(system, user) -> dict


def parse_json(text: str) -> dict:
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        out = json.loads(t)
    except json.JSONDecodeError:
        a, b = t.find("{"), t.rfind("}")
        if a < 0 or b <= a:
            raise LlmError(f"no JSON in answer: {t[:120]}")
        out = json.loads(t[a:b + 1], strict=False)
    if not isinstance(out, dict):
        raise LlmError("answer is not a JSON object")
    return out


async def _run(cmd: list[str], text: str, cwd: str, timeout_s: float) -> tuple[int, str, str]:
    p = await asyncio.create_subprocess_exec(*cmd, cwd=cwd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.PIPE, start_new_session=True)
    try:
        out, err = await asyncio.wait_for(p.communicate(text.encode()), timeout_s)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        try:
            os.killpg(p.pid, signal.SIGKILL)  # only the process group started here
        except ProcessLookupError:
            pass
        raise
    return p.returncode or 0, out.decode(errors="replace"), err.decode(errors="replace")


async def _claude(model: str, effort: str | None, system: str, user: str, timeout_s: float) -> Answer:
    with tempfile.TemporaryDirectory(prefix="op-llm-") as d:
        sp = os.path.join(d, "system.txt")
        with open(sp, "w") as f:
            f.write(system)
        cmd = [shutil.which(os.getenv("OPERATOR_CLAUDE_BIN", "claude")) or "claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config",
               "--setting-sources", "", "--no-session-persistence", "--output-format", "json", "--system-prompt-file", sp]
        if effort:
            cmd += ["--effort", effort]
        code, out, err = await _run(cmd, user, d, timeout_s)
    try:
        j = json.loads(out.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        raise LlmError(f"claude exit {code}: {(err or out)[-200:]}")
    if code or j.get("is_error"):
        raise LlmError(f"claude: {str(j.get('result') or j.get('subtype'))[:200]}")
    u = j.get("usage") or {}
    tin = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return Answer(parse_json(j.get("result") or ""), "claude-cli", model, tin, int(u.get("output_tokens") or 0), j.get("total_cost_usd"))


async def _codex(model: str, effort: str | None, system: str, user: str, timeout_s: float) -> Answer:
    with tempfile.TemporaryDirectory(prefix="op-llm-") as d:
        prompt = ("Answer one request as a plain text model. Do not run commands or read files; everything you need is below.\n\n"
                  f"=== INSTRUCTIONS ===\n{system}\n\n=== REQUEST ===\n{user}")
        cmd = [shutil.which(os.getenv("OPERATOR_CODEX_BIN", "codex")) or "codex", "exec", "--ignore-user-config", "-m", model,
               "-c", f'model_reasoning_effort="{effort or "low"}"', "-s", "read-only", "--skip-git-repo-check", "--ephemeral", "--json", "-C", d, "-"]
        code, out, err = await _run(cmd, prompt, d, timeout_s)
    text, usage = "", {}
    for line in out.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "item.completed" and (e.get("item") or {}).get("type") == "agent_message":
            text = e["item"].get("text", "")
        if e.get("type") == "turn.failed":
            err = str((e.get("error") or {}).get("message") or e)
        if e.get("type") == "turn.completed":
            usage = e.get("usage") or {}
    if code or not text:
        raise LlmError(f"codex exit {code}: {(err or out)[:200]}")
    return Answer(parse_json(text), "codex-cli", model, int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0), None)


OUT_OF_QUOTA = re.compile(r"usage limit|hour limit|weekly limit|limit reached|rate limit|quota", re.I)
_out_until: dict[str, float] = {}
last_out = 0.0  # when all models were last out of quota together


async def ask(route: list[dict], system: str, user: str, *, timeout_s: float = 45) -> Answer:
    """Try each route entry in order, once each, inside one overall time limit."""
    tried, deadline = [], time.time() + timeout_s * max(1, len(route))
    for r in route:
        provider, model, effort = r["provider"], r["name"], r.get("effort")
        if _out_until.get(provider, 0) > time.time() and r is not route[-1]:
            tried.append(f"{provider}/{model}: skipped, out of quota")
            continue
        sem = _gate.setdefault(provider, asyncio.Semaphore(_LIMITS[provider]))
        async with sem:
            t0 = time.time()
            left = min(timeout_s, deadline - t0)
            if left < 3:
                break
            try:
                if provider == "stub":
                    a = Answer(STUB(system, user), provider, model, len(system + user) // 4, 50, 0.0)
                else:
                    a = await (_claude if provider == "claude-cli" else _codex)(model, effort, system, user, left)
                a.seconds, a.tried = round(time.time() - t0, 2), tried
                return a
            except asyncio.TimeoutError:
                tried.append(f"{provider}/{model}: timeout after {left:.0f}s")
            except (LlmError, OSError, json.JSONDecodeError) as e:
                tried.append(f"{provider}/{model}: {str(e)[:180]}")
                if OUT_OF_QUOTA.search(str(e)):
                    _out_until[provider] = time.time() + 600  # ask again in ten minutes, not on every call
    if tried and all(OUT_OF_QUOTA.search(t) or "out of quota" in t for t in tried) and len(tried) == len(route):
        global last_out
        last_out = time.time()
        raise OutOfQuota("; ".join(tried))
    if tried and all(": timeout after" in t or "out of quota" in t for t in tried):
        raise Unreachable("; ".join(tried))
    raise LlmError("; ".join(tried) or "no time left")
