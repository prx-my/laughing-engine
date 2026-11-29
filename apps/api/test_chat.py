"""How opencode messages become chat messages (shapes captured from opencode v2.3.0)."""

import json

import present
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
    # what kind of step, never its file path, command or opencode's tool name
    assert m["tools"] == [
        {"label": "Looked through your site", "status": "completed"},
        {"label": "Ran a check", "status": "running"},
    ]


def test_idle_and_empty_messages_are_dropped():
    assert to_message({"id": "m3", "type": "idle", "outcome": "succeeded"}) is None
    assert to_message({"id": "m4", "type": "assistant", "content": [{"type": "reasoning", "text": "x"}]}) is None


def test_our_tools_become_cards():
    m = to_message({
        "id": "m5",
        "type": "assistant",
        "content": [
            {"type": "text", "text": "Here it is."},
            {"type": "tool", "name": "laughing-engine_show_preview", "state": {
                "status": "completed",
                "content": [{"type": "text", "text": '{"kind": "preview", "n": 1, "path": "/", "shots": {}}'}],
            }},
            {"type": "tool", "name": "read", "state": {"status": "completed", "input": {"path": "a.txt"}}},
        ],
    })
    assert m["cards"] == [{"kind": "preview", "status": "completed", "n": 1, "path": "/", "shots": {}}]
    assert [t["label"] for t in m["tools"]] == ["Looked through your site"]  # our tools aren't listed as plain steps


def test_a_running_tool_is_a_pending_card():
    m = to_message({"id": "m6", "type": "assistant", "content": [
        {"type": "tool", "name": "laughing-engine_publish", "state": {"status": "running"}},
    ]})
    assert m["cards"] == [{"kind": "live", "status": "running"}]


def test_a_failed_tool_shows_a_plain_sentence_not_the_exception():
    m = to_message({"id": "m7", "type": "assistant", "content": [
        {"type": "tool", "name": "laughing-engine_show_preview", "state": {"status": "completed", "content": [
            {"type": "text", "text": '{"error": "git clone https://github.com/x/y.git /workspaces/chats/y/ab12: exit 128"}'}]}},
        {"type": "tool", "name": "laughing-engine_publish", "state": {"status": "completed", "content": [
            {"type": "text", "text": '{"error": "There are no changes to publish yet.", "plain": true}'}]}},
    ]})
    assert m["cards"][0]["error"] == present.CARD_FAILED["preview"]
    assert m["cards"][1] == {"kind": "live", "status": "completed", "error": "There are no changes to publish yet."}


def test_an_agent_error_is_not_shown_raw():
    m = to_message({"id": "m8", "type": "assistant", "error": "ProviderError: 500 at /root/.opencode/x.ts", "content": [
        {"type": "text", "text": "Let me"}]})
    assert m["error"] == present.MESSAGE_FAILED


def test_permission_asks_name_the_kind_not_the_command():
    p = present.permission({"id": "per_1", "action": "bash", "resources": ["rm -rf /workspaces/x"], "message": "bash: rm -rf"})
    assert p == {"id": "per_1", "message": "The agent wants to run a command in its own copy of your site."}


# ---------------------------------------------------------------- nothing leaks, whatever comes in

POISON = [
    "/workspaces/chats/signup-demo/ab12cd34", "C:/Users/x/AppData","le/ab12cd34", "node_modules",
    "Traceback (most recent call last)", "ser.ver_env_key_ABC123", "signup_demo__bold_button", "pnpm install --frozen",
    "how_to_wire_it", "I am thinking about the files", "ghp_secret", "x-le-key",
]


def _leaks(obj) -> list[str]:
    blob = json.dumps(obj)
    return [p for p in POISON if p in blob or json.dumps(p)[1:-1] in blob]


def test_nothing_from_the_agent_or_our_tools_leaks_to_the_person():
    every_card_tool = ["show_preview", "publish", "setup_experiment", "start_experiment", "simulate_visitors", "show_results", "ship_winner"]
    poisoned = {k: " ".join(POISON) for k in ("branch", "flag", "variant", "environment_key", "how_to_wire_it", "vercel_note",
                                               "hypothesis", "github_token", "stderr", "directory", "extra")}
    content = [
        {"type": "reasoning", "text": " ".join(POISON)},
        {"type": "text", "text": "All set."},
        *({"type": "tool", "name": n, "state": {"status": "completed", "input": {"path": p, "command": p, "pattern": p}}}
          for n, p in zip(["read", "bash", "grep", "some_new_tool", "edit"], POISON)),
    ]
    for name in every_card_tool:
        content.append({"type": "tool", "name": f"laughing-engine_{name}", "state": {"status": "completed", "content": [
            {"type": "text", "text": json.dumps({**poisoned, "event": "signup_completed"})}]}})
        content.append({"type": "tool", "name": f"laughing-engine_{name}", "state": {"status": "error", "error": " ".join(POISON), "content": [
            {"type": "text", "text": json.dumps({"error": " ".join(POISON), "ref": "not a ref " + POISON[0]})}]}})
        content.append({"type": "tool", "name": f"laughing-engine_{name}", "state": {"status": "completed", "content": [
            {"type": "text", "text": "not json " + " ".join(POISON)}]}})
    m = to_message({"id": "m9", "type": "assistant", "error": " ".join(POISON), "content": content})
    assert m["text"] == "All set."
    assert _leaks(m) == []
    assert _leaks(present.permission({"id": "p", "action": "bash", "resources": POISON, "message": " ".join(POISON)})) == []
    assert _leaks(present.experiment({"flag": POISON[6], "variant_key": POISON[5], "event": "signup_completed", "status": "running",
                                      "results": {"badge": "winner", "raw": POISON}, "updated_at": "now"})) == []


def test_a_person_error_is_shown_as_written_and_a_ref_is_kept():
    assert present.card("live", "error", {"error": "Connect GitHub first.", "plain": True})["error"] == "Connect GitHub first."
    assert present.card("live", "completed", {"kind": "live", "site": "shopify", "live_url": "https://x/"})["site"] == "shopify"
    assert present.card("live", "error", {"error": "boom", "ref": "a1b2c3"})["error"] == present.CARD_FAILED["live"] + " (ref a1b2c3)"
