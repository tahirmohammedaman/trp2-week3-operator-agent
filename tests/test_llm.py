"""The model router, with no model called."""

import pytest

from operator_agent import llm


async def test_a_provider_out_of_quota_is_skipped_and_the_reason_is_kept(monkeypatch):
    calls = []

    async def codex(*a):
        calls.append("codex")
        raise llm.LlmError("codex exit 1: You've hit your usage limit. Try again at 9:22 PM.")

    async def claude(*a):
        calls.append("claude")
        return llm.Answer({"ok": True}, "claude-cli", "m", 1, 1, 0.0)
    monkeypatch.setattr(llm, "_codex", codex)
    monkeypatch.setattr(llm, "_claude", claude)
    monkeypatch.setattr(llm, "_out_until", {})
    route = [{"provider": "codex-cli", "name": "a"}, {"provider": "claude-cli", "name": "b"}]
    first, second = await llm.ask(route, "s", "u"), await llm.ask(route, "s", "u")
    assert calls == ["codex", "claude", "claude"]
    assert "usage limit" in first.tried[0] and "out of quota" in second.tried[0]


async def test_the_limit_messages_of_the_sixth_full_run_mean_wait_and_not_a_bad_answer(monkeypatch):
    """Copied from that run's trace. Claude's words were not recognised, so open teams were handed to the owner."""
    async def codex(*a):
        raise llm.LlmError("codex exit 1: You’ve hit your usage limit. Upgrade to Pro, or try again at Dec 27")

    async def claude(*a):
        raise llm.LlmError("claude: You've hit your 5-hour limit · resets 11:50pm (Africa/Addis_Ababa)")
    monkeypatch.setattr(llm, "_codex", codex)
    monkeypatch.setattr(llm, "_claude", claude)
    monkeypatch.setattr(llm, "_out_until", {})
    route = [{"provider": "claude-cli", "name": "a"}, {"provider": "codex-cli", "name": "b"}]
    for _ in range(2):  # the second time, the first provider is skipped
        with pytest.raises(llm.OutOfQuota):
            await llm.ask(route, "s", "u")
