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
    "live": ("live_url", "state", "github_url", "pushed", "site"),
    "merged": ("pr_url", "site_url"),
    "experiment": ("state", "goal", "metrics"),
    "visitors": ("sent", "planned", "simulated", "now", "new", "round", "rounds", "minutes_left"),
    "results": ("badge", "sentence", "now", "new", "chance_to_win", "lift", "lift_low", "lift_high", "split_ok",
                "final", "as_of", "next_update_minutes", "updated_now", "test", "goal", "metrics", "rounds", "outlook",
                "conversions_over_time", "visitors_over_time"),
    "shipped": ("winner",),
    "report": ("url", "title"),
}
CARD_FAILED = {
    "preview": "The screenshots didn't come through this time.",
    "live": "It couldn't go live this time.",
    "merged": "It couldn't go on the real site this time.",
    "experiment": "The test couldn't be set up this time.",
    "visitors": "The visitors couldn't be sent this time.",
    "results": "The latest numbers couldn't be fetched this time.",
    "shipped": "The test couldn't be finished this time.",
    "report": "The report couldn't be made this time.",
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
            shown[key] = NESTED[key](out[key]) if key in NESTED else out[key]
    if out.get("error") or status == "error":
        if out.get("plain") and isinstance(out.get("error"), str):
            shown["error"] = out["error"][:300]
        else:
            ref = out.get("ref")
            shown["error"] = CARD_FAILED[kind] + (f" (ref {ref})" if isinstance(ref, str) and re.fullmatch(r"[0-9a-f]{6}", ref) else "")
    return shown


# Fields that hold lists or objects: only their named keys go through, so nothing nested slips out.
def _pick(obj, keys: tuple[str, ...]):
    return {k: obj[k] for k in keys if k in obj} if isinstance(obj, dict) else None


def _list_of(keys: tuple[str, ...], inner: dict | None = None):
    def pick(items):
        out = []
        for it in items if isinstance(items, list) else []:
            row = _pick(it, keys)
            if row is not None:
                for k, fn in (inner or {}).items():
                    if k in row:
                        row[k] = fn(row[k])
                out.append(row)
        return out
    return pick


_SIDE = ("visitors", "conversions", "rate", "total", "per_visitor")
_side = lambda v: _pick(v, _SIDE)  # noqa: E731
NESTED = {
    "now": _side, "new": _side,
    "metrics": _list_of(("label", "kind", "role", "better", "unit", "now", "new", "chance_to_win", "lift", "lift_low", "lift_high",
                         "state", "reading", "money"),
                        {"now": _side, "new": _side, "money": lambda v: _pick(v, ("unit", "per_visitor", "per_1000", "per_month", "text"))}),
    "outlook": lambda v: _pick(v, ("text", "towards", "visitors", "minutes")),
    # a visitors card says how many rounds (a number); a results card says how far they got (an object)
    "rounds": lambda r: r if isinstance(r, int) else _pick(r, ("sent", "total", "next_in_minutes")),
    "conversions_over_time": _list_of(("at", "now", "new")),
    "visitors_over_time": _list_of(("at", "now", "new")),
    "history": _list_of(("at", "visitors_now", "visitors_new", "metrics"),
                        {"metrics": _list_of(("now", "new", "chance_to_win", "lift", "lift_low", "lift_high"))}),
}


# ------------------------------------------------------------------ no emojis in replies

# One emoji character: pictographs, emoticons, transport, flags' letters and skin tones (U+1F000-1FAFF),
# misc symbols and dingbats (sun, heart, check marks), the few emoji in other blocks, and the invisible
# marks that turn a character into an emoji or join emojis together (keycap, variation selector, tags).
_E = ("[\U0001F000-\U0001FAFF☀-➿⬅-⬇⬛⬜⭐⭕⌚⌛⏩-⏳"
      "⏸-⏺〰〽㊗㊙️⃣\U000E0020-\U000E007F]")
# a run of emojis (joined ones too) and the spaces before it. The joiner is only removed between
# emojis: Hindi and other scripts use the same character inside words.
_EMOJI_RUN = re.compile(rf"[ \t]*(?:{_E}(?:‍{_E})*)+")


def no_emoji(text: str, chunk: bool = False) -> str:
    """The agent's text without emojis. chunk=True: a piece of a streamed reply (lines may not start in it)."""
    out = _EMOJI_RUN.sub("", text or "")
    if out == text or chunk:
        return out
    out = re.sub(r"(?m)^([ \t]*(?:[-*+]|\d+[.)])?) (?=\S)", lambda m: m.group(1) + (" " if m.group(1) else ""), out)
    return re.sub(r"(?m)^[ \t]*(?:[-*+]|\d+[.)])[ \t]*$\n?", "", out)  # a bullet that was only an emoji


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
    """A chat's test for the browser: what it counts (in words), its state, numbers and history; never its keys."""
    if not exp:
        return None
    results = exp.get("results")
    shown = {"status": exp.get("status"), "goal": goal(exp.get("event")), "updated_at": exp.get("updated_at"),
             "results": {k: (NESTED[k](results[k]) if k in NESTED else results[k]) for k in CARD_FIELDS["results"] if k in results}
             if isinstance(results, dict) else None}
    for key in ("metrics", "history", "rounds"):
        if exp.get(key) is not None:
            shown[key] = NESTED[key](exp[key])
    return shown


# ------------------------------------------------------------------ the number check (results Q&A)

NUMBERS_CHECK = "Some numbers in this answer aren't in the test's results. Check the numbers on the card."
# a number as people write it: 13.8, 1,200, −25, +67 (a % or "per visitor" after it doesn't matter)
_NUMBER = re.compile(r"(?<![\w.])[-+−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])|(?<![\w.])[-+−]?\d+(?:\.\d+)?(?![\w])")
# Flagsmith's own thresholds and the test's fixed facts, which the agent may quote when explaining
_ALWAYS = {50.0, 5.0, 95.0, 100.0, 0.0}


def _values(obj, out: set[float]) -> None:
    """Every number in a card, and the same number as a percentage (0.138 → 13.8)."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.add(abs(float(obj)))
        if abs(obj) <= 10:
            out.add(abs(float(obj)) * 100)
    elif isinstance(obj, dict):
        for v in obj.values():
            _values(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _values(v, out)


def _numbers_in(text: str) -> list[tuple[float, int]]:
    """Numbers written in a text that claim a result, with how many decimals each was written with.

    Plain small counts ("2 versions", "3 fields", "in 5 minutes") are left out: they aren't measurements.
    A number with a %, a decimal point or a sign, or one above 12, is always checked."""
    found = []
    for m in _NUMBER.finditer(text or ""):
        raw = m.group(0)
        clean = raw.replace(",", "").replace("−", "-").lstrip("+-")
        decimals = len(clean.split(".")[1]) if "." in clean else 0
        value = float(clean)
        percent = (text or "")[m.end():m.end() + 2].lstrip().startswith("%")
        signed = raw[:1] in "+-−"
        if not percent and not signed and decimals == 0 and value <= 12:
            continue
        found.append((value, decimals))
    return found


def _on_sheet(x: float, decimals: int, allowed: set[float]) -> bool:
    """Whether x is one of the allowed numbers, as rounded to the decimals it was written with."""
    tolerance = 0.5 * 10 ** -decimals + 1e-9
    return any(abs(x - v) <= tolerance for v in allowed)


def check_numbers(messages: list[dict]) -> None:
    """Flag replies about results that quote a number the results don't contain.

    Deterministic: every number in a reply is compared with the numbers on the results cards of the
    same turn (the fact sheet the agent was given), the person's own message, and Flagsmith's fixed
    thresholds, allowing for rounding. Only turns where the agent fetched results are checked, so
    other replies ("I removed 2 fields") are left alone. Marks a flagged message with "check"."""
    allowed: set[float] = set()
    results_seen = False
    for m in messages:
        if m.get("who") == "you":
            allowed = set(_ALWAYS)
            results_seen = False
            for x, _ in _numbers_in(m.get("text", "")):
                allowed.add(x)
            continue
        for c in m.get("cards") or []:
            if c.get("kind") in ("results", "visitors") and not c.get("error"):
                results_seen = results_seen or c.get("kind") == "results"
                _values(c, allowed)
                both = [(c.get(side) or {}).get("visitors") for side in ("now", "new")]
                if all(isinstance(v, int) for v in both):
                    allowed.add(float(sum(both)))  # "600 visitors so far" is on the fact sheet too
        if results_seen and m.get("text"):
            stray = [x for x, d in _numbers_in(m["text"]) if not _on_sheet(x, d, allowed)]
            if stray:
                m["check"] = NUMBERS_CHECK
