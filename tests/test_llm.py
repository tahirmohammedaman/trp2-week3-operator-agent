"""The model router, with no model called."""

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
