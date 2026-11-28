"""How opencode messages become chat messages (shapes captured from opencode v2.3.0)."""

from chat import to_message


def test_user_message():
    assert to_message({"id": "m1", "type": "user", "text": "hi"}) == {"id": "m1", "who": "you", "text": "hi"}


def test_assistant_text_and_tools():
    m = to_message({
        "id": "m2",
        "type": "assistant",
        "content": [
            {"type": "reasoning", "text": "thinking"},
            {"type": "text", "text": "I'll read it."},
            {"type": "tool", "name": "read", "state": {"status": "completed", "input": {"path": "C:\\w\\.workspaces\\demo\\app\\page.tsx"}}},
            {"type": "tool", "name": "bash", "state": {"status": "running", "input": {"command": "pnpm build"}}},
        ],
    })
    assert m["who"] == "bot"
    assert m["text"] == "I'll read it."  # reasoning is not shown
    assert m["tools"] == [
        {"name": "read", "status": "completed", "target": "C:\\w\\.workspaces\\demo\\app\\page.tsx"},
        {"name": "bash", "status": "running", "target": "pnpm build"},
    ]


def test_idle_and_empty_messages_are_dropped():
    assert to_message({"id": "m3", "type": "idle", "outcome": "succeeded"}) is None
    assert to_message({"id": "m4", "type": "assistant", "content": [{"type": "reasoning", "text": "x"}]}) is None
