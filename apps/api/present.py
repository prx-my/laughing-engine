"""The one boundary between the agent's world and what a person sees (web and WhatsApp).

Allowlist, not blocklist: nothing the agent or our tools produce reaches a person unless it is
named here. opencode's tool names, their inputs (file paths, shell commands, patterns), its
reasoning, raw errors, and our tools' internal fields (flag keys, environment keys, wiring
instructions, branch names) stay on the server. It decides by the *kind* of thing, never by
reading its content, so it works the same for any repo, store or site.

Errors: a message is shown as written only when it was written for people — raised as
PersonError, or returned by a tool with "plain": True. Every other failure is shown as a fixed
sentence for that kind of card, with a short reference the server log can be searched for.
"""

import re
import secrets


class PersonError(Exception):
    """A failure whose message is written for the person: plain words, no code, paths or keys."""


def new_ref() -> str:
    return secrets.token_hex(3)


# ------------------------------------------------------------------ steps (opencode's own tools)

_LOOKED = "Looked through your site"
_CHANGED = "Made a change"
STEP_LABELS = {
    "read": _LOOKED, "glob": _LOOKED, "grep": _LOOKED, "list": _LOOKED, "codesearch": _LOOKED,
    "edit": _CHANGED, "write": _CHANGED, "patch": _CHANGED, "multiedit": _CHANGED, "apply_patch": _CHANGED,
    "bash": "Ran a check", "webfetch": "Looked something up", "websearch": "Looked something up",
    "todowrite": "Planned the work", "todoread": "Planned the work", "task": "Worked on a part of it",
}
STEP_OTHER = "Worked on it"


def step(name: str, status: str | None) -> dict:
    return {"label": STEP_LABELS.get((name or "").lower(), STEP_OTHER), "status": _status(status)}


def _status(value) -> str | None:
    return value if value in ("pending", "running", "completed", "error") else None


# ------------------------------------------------------------------ cards (our tools)

# Every field the browser may get, per card kind. Anything else a tool returns stays here.
CARD_FIELDS: dict[str, tuple[str, ...]] = {
    "preview": ("n", "path", "summary", "shots", "preview_url"),
    "live": ("live_url", "state", "github_url", "pushed"),
    "experiment": ("state", "goal"),
    "visitors": ("sent", "simulated", "now", "new"),
    "results": ("badge", "sentence", "now", "new", "chance_to_win", "lift", "lift_low", "lift_high", "split_ok",
                "final", "as_of", "next_update_minutes", "updated_now", "test", "goal",
                "conversions_over_time", "visitors_over_time"),
    "shipped": ("winner",),
}
CARD_FAILED = {
    "preview": "The screenshots didn't come through this time.",
    "live": "It couldn't go live this time.",
    "experiment": "The test couldn't be set up this time.",
    "visitors": "The visitors couldn't be sent this time.",
    "results": "The latest numbers couldn't be fetched this time.",
    "shipped": "The test couldn't be finished this time.",
}


def goal(event: str | None) -> str | None:
    """An event key ("signup_completed") as words ("signup completed")."""
    return re.sub(r"[_.\-]+", " ", event).strip() if event else None


def card(kind: str, status: str | None, out: dict | None) -> dict:
    """What a person sees of one of our tool calls: allowlisted fields, or a plain failure."""
    out = out or {}
    shown = {"kind": kind, "status": _status(status)}
    if out.get("event") and "goal" in CARD_FIELDS[kind]:
        out = {**out, "goal": goal(out["event"])}
    if out.get("branch"):
        out = {**out, "pushed": True}
    for key in CARD_FIELDS[kind]:
        if key in out and out[key] is not None:
            shown[key] = out[key]
    if out.get("error") or status == "error":
        if out.get("plain") and isinstance(out.get("error"), str):
            shown["error"] = out["error"][:300]
        else:
            ref = out.get("ref")
            shown["error"] = CARD_FAILED[kind] + (f" (ref {ref})" if isinstance(ref, str) and re.fullmatch(r"[0-9a-f]{6}", ref) else "")
    return shown


# ------------------------------------------------------------------ messages, permissions, tests

MESSAGE_FAILED = "Something went wrong on our side. Send your message again to carry on."

PERMISSION_ASKS = {
    "bash": "The agent wants to run a command in its own copy of your site.",
    "edit": "The agent wants to change a file in its own copy of your site.",
    "external_directory": "The agent wants to look outside its copy of your site.",
    "webfetch": "The agent wants to open a web page.",
}
PERMISSION_OTHER = "The agent wants to do something outside what it usually does."


def permission(r: dict) -> dict:
    action = r.get("action") or ""
    return {"id": r["id"], "message": PERMISSION_ASKS.get(action, PERMISSION_OTHER)}


def experiment(exp: dict | None) -> dict | None:
    """A chat's test for the browser: its state and numbers, not its flag or variant keys."""
    if not exp:
        return None
    results = exp.get("results")
    return {
        "status": exp.get("status"), "goal": goal(exp.get("event")), "updated_at": exp.get("updated_at"),
        "results": {k: results[k] for k in CARD_FIELDS["results"] if k in results} if isinstance(results, dict) else None,
    }
