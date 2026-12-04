"""The agent's Flagsmith tools: set up a test, start it, send visitors, read results, ship the winner.

Each app project has its own environment in the team's Flagsmith project; each chat has at
most one experiment. A test counts what the person picked (the agent asks first): one goal,
and up to three watch-outs that mustn't get worse. Flagsmith can count an event four ways
(occurrence, count, sum, mean), so only those are offered. Every tool returns a card the chat draws.

Simulated visitors arrive in rounds, one per Flagsmith recalculation (every 5 minutes), and the
numbers at each recalculation are kept as a snapshot: that history is what the charts draw.
"""

import asyncio
import json
import math
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist

import mcp_server
from db import DB
from flagsmith_client import Flagsmith, simulate
from flagsmith_dashboard import experiment_url

FLAG_NAME = re.compile(r"^[a-z0-9_]{2,40}$")
EVENT_NAME = re.compile(r"^[A-Za-z0-9_.-]{2,60}$")
REFRESH_EVERY = 300   # Flagsmith recalculates results at most once every 5 minutes
SETTLE = 45           # seconds for simulated visitors' events to reach Flagsmith
ROUND_GAP = REFRESH_EVERY + 20  # one round of simulated visitors per recalculation: each is its own point on the charts
KINDS = ("occurrence", "count", "sum", "mean")  # what Flagsmith can count (docs: experimentation/statistics)
MAX_METRICS = 4
HISTORY_MAX = 200
FAILED = "Couldn't"  # how a failed step starts in the activity log


def _when(stamp: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")) if stamp else None
    except ValueError:
        return None


MIN_VISITORS, MIN_CONVERSIONS = 50, 5  # Flagsmith's own bar for showing results; we add none of our own


def ready(kind: str | None, now: dict, new: dict) -> bool:
    """Whether Flagsmith has enough data for this metric: 50+ visitors per version, and 5+ conversions
    per version for yes/no (occurrence) metrics (Flagsmith docs, experimentation/statistics)."""
    if min(int(now.get("n", 0)), int(new.get("n", 0))) < MIN_VISITORS:
        return False
    if (kind or "occurrence") == "occurrence":
        return min(float(now.get("sum", 0)), float(new.get("sum", 0))) >= MIN_CONVERSIONS
    return True


WINNING, LOSING = 0.95, 0.05  # Flagsmith: a variant is winning above 95% chance to win, losing below 5%


def state_of(kind: str | None, better: str | None, now: dict, new: dict, chance: float | None) -> str:
    """One metric's state, by Flagsmith's own rules. "too early": not enough data yet. Then from the chance the
    new version is higher: above 95% or below 5% is clear; anything between is "no clear difference yet"
    (the numbers still stand). Flipped for metrics where less is better."""
    if not ready(kind, now, new) or chance is None:
        return "too early"
    if LOSING < chance < WINNING:
        return "no clear difference yet"
    # Flagsmith's chance to win already follows the metric's direction (for "less is better" metrics it's the
    # chance the new version is lower), so it is used as it is. Seen live: more form errors → 26% chance to win.
    return "clearly better" if chance >= WINNING else "clearly worse"


def _verdict(n_new: int, n_now: int, chance: float | None, enough: bool = True) -> tuple[str, str]:
    """A badge and one plain sentence from the numbers (readiness is Flagsmith's: see ready())."""
    if chance is None or not enough:
        return "collecting", "Still collecting visitors before the numbers mean anything."
    if chance >= 0.95:
        return "winner", "The new version is the clear winner."
    if chance <= 0.05:
        return "loser", "The current version is clearly better."
    if chance >= 0.8:
        return "leaning", "The new version is ahead, but it isn't certain yet."
    if chance <= 0.2:
        return "leaning-current", "The current version is ahead, but it isn't certain yet."
    return "tied", "Too close to call so far."


def _side(v: dict) -> dict:
    n, total = int(v.get("n", 0)), float(v.get("sum", 0))
    return {"visitors": n, "total": total, "per_visitor": total / n if n else None}


def _watch(metric: dict, inf: dict, now: dict, new: dict) -> str:
    """A watch-out's state: fine, worse (clearly moved the wrong way) or collecting."""
    st = state_of(metric.get("kind"), metric.get("better"), now, new, inf.get("chance_to_win"))
    return {"too early": "collecting", "clearly worse": "worse"}.get(st, "fine")


def _num(x: float) -> float | int:
    return int(x) if float(x).is_integer() else x


def normalize_metrics(raw, event: str | None = None) -> list[dict]:
    """The agent's metric choices → [{event, kind, better, role, label, typical_value?, rate?}], goal first."""
    items = raw if isinstance(raw, list) and raw else ([{"event": event}] if event else [])
    out, seen = [], set()
    for m in items[:MAX_METRICS]:
        if not isinstance(m, dict):
            continue
        ev = re.sub(r"[^a-zA-Z0-9_.-]", "_", str(m.get("event") or "")).strip("_")
        kind = str(m.get("kind") or "occurrence").lower()
        if not EVENT_NAME.match(ev) or kind not in KINDS or (ev, kind) in seen:
            raise ValueError("each metric needs an event name (letters, numbers, _) and a kind: occurrence, count, sum or mean")
        seen.add((ev, kind))
        item = {"event": ev, "kind": kind, "better": "less" if str(m.get("better")).lower() == "less" else "more",
                "role": "goal" if not out else "watch", "label": str(m.get("label") or ev.replace("_", " "))[:60]}
        if kind in ("sum", "mean"):
            item["typical_value"] = float(m.get("typical_value") or 1)
            if m.get("unit"):
                item["unit"] = str(m["unit"]).strip()[:5]  # e.g. "$", "€", "₹": money gets a per-month estimate
        if item["role"] == "watch":
            item["rate"] = min(max(float(m.get("rate") or 0.3), 0.01), 1.0)
        out.append(item)
    if not out:
        raise ValueError("give at least one metric: the goal first, then up to three watch-outs")
    return out


def summarize(raw: dict, variant_key: str, metrics: list[dict] | None = None) -> dict:
    """Flagsmith's results payload → the numbers a beginner needs, for the goal and every watch-out."""
    payload = (raw.get("results") or {}).get("payload") or {}
    found = payload.get("metrics") or [{}]
    metrics = metrics or [{"kind": "occurrence", "better": "more", "role": "goal", "label": None}]

    def of(i: int, m: dict) -> dict:
        mid = m.get("metric_id")
        match = next((x for x in found if mid is not None and x.get("metric_id") == mid), None)
        return match or (found[i] if i < len(found) else {})

    goal = of(0, metrics[0])
    variants = goal.get("variants") or {}
    now, new = variants.get("control", {}), variants.get(variant_key, {})
    inf = (goal.get("inference") or {}).get(variant_key) or {}
    n_now, n_new = int(now.get("n", 0)), int(new.get("n", 0))
    c_now, c_new = float(now.get("sum", 0)), float(new.get("sum", 0))
    chance = inf.get("chance_to_win")
    # "fewer is better" goals: Flagsmith's chance is for "more", so flip it for the verdict
    enough = ready(metrics[0].get("kind"), now, new)
    badge, sentence = _verdict(n_new, n_now, chance, enough)  # chance already follows the goal's direction

    every = []
    for i, m in enumerate(metrics):
        x = of(i, m)
        v = x.get("variants") or {}
        mi = (x.get("inference") or {}).get(variant_key) or {}
        raw_now, raw_new = v.get("control", {}), v.get(variant_key, {})
        a, b = _side(raw_now), _side(raw_new)
        every.append({"label": m.get("label"), "kind": m.get("kind"), "role": m.get("role"), "better": m.get("better"), "unit": m.get("unit"),
                      "now": a, "new": b, "chance_to_win": mi.get("chance_to_win"), "lift": mi.get("lift"),
                      "lift_low": mi.get("ci_low"), "lift_high": mi.get("ci_high"),
                      "reading": state_of(m.get("kind"), m.get("better"), raw_now, raw_new, mi.get("chance_to_win")),
                      "state": _watch(m, mi, raw_now, raw_new) if m.get("role") == "watch" else badge})
    worse = [w["label"] for w in every if w["role"] == "watch" and w["state"] == "worse"]
    if worse and badge in ("winner", "leaning"):
        badge, sentence = "careful", f"The new version is ahead, but {' and '.join(worse)} got worse."

    srm = payload.get("srm_p_value")
    split_ok = srm is None or srm >= 0.01  # a lopsided split means the numbers can't be trusted
    if not split_ok:
        badge, sentence = "untrusted", "Visitors weren't split evenly, so these numbers can't be trusted yet."
    timeline = [
        {"at": p["bucket"], "now": (p.get("converted_identities") or {}).get("control", 0),
         "new": (p.get("converted_identities") or {}).get(variant_key, 0)}
        for p in ((goal.get("conversions_timeseries") or {}).get("points") or [])
    ]
    exposures = [
        {"at": p["bucket"], "now": (p.get("new_identities") or {}).get("control", 0),
         "new": (p.get("new_identities") or {}).get(variant_key, 0)}
        for p in ((payload.get("exposures_timeseries") or {}).get("points") or [])
    ]
    return {
        "badge": badge, "sentence": sentence,
        "now": {"visitors": n_now, "conversions": _num(c_now), "rate": c_now / n_now if n_now else None},
        "new": {"visitors": n_new, "conversions": _num(c_new), "rate": c_new / n_new if n_new else None},
        "chance_to_win": chance, "lift": inf.get("lift"), "lift_low": inf.get("ci_low"), "lift_high": inf.get("ci_high"),
        "split_ok": split_ok, "final": bool((raw.get("results") or {}).get("is_final")),
        "as_of": (raw.get("results") or {}).get("as_of"), "metrics": every,
        "conversions_over_time": timeline, "visitors_over_time": exposures,
    }


def _pace(history: list[dict]) -> float | None:
    """Visitors per minute over the snapshots so far (None until two snapshots exist)."""
    if len(history) < 2:
        return None
    first, last = _when(history[0].get("at")), _when(history[-1].get("at"))
    n0 = history[0]["visitors_now"] + history[0]["visitors_new"]
    n1 = history[-1]["visitors_now"] + history[-1]["visitors_new"]
    minutes = (last - first).total_seconds() / 60 if first and last else 0
    return (n1 - n0) / minutes if minutes > 0 and n1 > n0 else None


def _span(minutes: float) -> str:
    if minutes < 90:
        return f"about {max(1, round(minutes))} minutes"
    if minutes < 48 * 60:
        return f"about {round(minutes / 60)} hours"
    if minutes < 90 * 24 * 60:
        return f"about {round(minutes / 1440)} days"
    return "more than three months"


def outlook(numbers: dict, history: list[dict]) -> dict | None:
    """An estimate of how long until the main goal is clear, at the pace visitors have arrived so far.

    Flagsmith's chance to win implies how strong the evidence is now (z = inverse normal of the chance);
    evidence grows with the square root of visitors, so reaching Flagsmith's 95% line needs about
    n * (1.645 / z)^2 visitors. An estimate: it assumes the difference and the pace hold. None when the
    goal is already clear or there's nothing to go on."""
    goal = (numbers.get("metrics") or [{}])[0]
    chance = goal.get("chance_to_win")
    n = numbers["now"]["visitors"] + numbers["new"]["visitors"]
    if chance is None or not n or chance >= WINNING or chance <= LOSING:
        return None
    z = NormalDist().inv_cdf(min(max(chance, 1e-6), 1 - 1e-6))
    if abs(z) < 0.15:
        return {"text": "Too close to estimate: the two versions are nearly level.", "towards": None}
    more = max(0, n * (NormalDist().inv_cdf(WINNING) / abs(z)) ** 2 - n)
    towards = "new" if z > 0 else "current"
    pace = _pace(history)
    if not pace:
        return {"text": f"About {round(more):,} more visitors until it's clear, if the difference holds.",
                "towards": towards, "visitors": round(more)}
    when = _span(more / pace)
    return {"text": f"{when[0].upper()}{when[1:]} more at this pace (about {round(more):,} visitors), if the difference holds.",
            "towards": towards, "visitors": round(more), "minutes": round(more / pace)}


def money(metric: dict, history: list[dict], real_traffic: bool = True) -> dict | None:
    """For a "total" metric with a currency: extra per visitor, per 1,000 visitors, and per month at this pace
    (only with real visitors: simulated ones arrive far faster than real traffic, so a month of them means nothing)."""
    if metric.get("kind") != "sum" or not metric.get("unit") or metric.get("reading") == "too early":
        return None  # no estimate from too little data (Flagsmith's own bar)
    a, b = metric["now"].get("per_visitor"), metric["new"].get("per_visitor")
    if a is None or b is None:
        return None
    extra, unit = b - a, metric["unit"]
    sign = "" if extra >= 0 else "-"
    out = {"unit": unit, "per_visitor": round(extra, 2), "per_1000": round(extra * 1000),
           "text": f"{sign}{unit}{abs(extra * 1000):,.0f} per 1,000 visitors"}
    pace = _pace(history) if real_traffic else None
    if pace:
        out["per_month"] = round(extra * pace * 60 * 24 * 30)
        out["text"] += f", about {sign}{unit}{abs(out['per_month']):,} a month at this pace"
    out["text"] += ", if the difference holds"
    return out


CANNOT_TELL = [
    "why visitors behaved as they did (the test counts what happened, not the reasons)",
    "results for groups of visitors, such as by device, country or traffic source (Flagsmith doesn't split results)",
    "anything the site doesn't send as an event (the test only counts the metrics listed here)",
    "what will happen later or with other visitors (it describes the visitors so far)",
]
STATES_MEAN = {
    "too early": "Flagsmith hasn't enough data yet (it needs 50+ visitors per version, and 5+ conversions for yes/no "
                 "metrics). Quote the numbers, and say it's too early to call.",
    "no clear difference yet": "the likely range includes no change. Quote the numbers, and say it isn't clear yet.",
    "clearly better / clearly worse": "the whole likely range is on one side of no change.",
}


def _pct(x: float | None, digits: int = 1) -> str | None:
    return None if x is None else f"{x * 100:.{digits}f}%"


def _signed(x: float | None) -> str | None:
    return None if x is None else f"{'+' if x >= 0 else '-'}{abs(x) * 100:.0f}%"


def fact_sheet(numbers: dict, test_status: str, rounds: dict | None = None) -> dict:
    """Everything the agent may say about the results, computed here from Flagsmith's numbers.

    The agent writes sentences from this and never computes numbers itself; the server checks the
    numbers in its reply against the same results (present.check_numbers)."""
    def per(m: dict, side: dict) -> str | None:
        v = side.get("per_visitor")
        if v is None:
            return None
        return _pct(v) if m.get("kind") == "occurrence" else f"{v:.2f} per visitor"

    metrics = [{
        "name": m["label"], "role": "main goal" if m["role"] == "goal" else "watch-out",
        "counted_as": {"occurrence": "share of visitors who did it", "count": "times per visitor",
                       "sum": "total per visitor", "mean": "average per visitor"}.get(m.get("kind"), m.get("kind")),
        "better_is": m.get("better", "more"),
        "current_version": per(m, m["now"]), "new_version": per(m, m["new"]),
        "totals": {"current_version": _num(m["now"]["total"]), "new_version": _num(m["new"]["total"])},
        "change": _signed(m.get("lift")),
        "likely_range": None if m.get("lift_low") is None else [_signed(m["lift_low"]), _signed(m["lift_high"])],
        "chance_new_is_better": _pct(m.get("chance_to_win"), 0),
        "state": m.get("reading"),
        "money_estimate": (m.get("money") or {}).get("text"),
    } for m in numbers.get("metrics", [])]
    arriving = rounds and rounds.get("sent", 0) < rounds.get("total", 0)
    return {
        "test": {"ready": "not started", "running": "running", "shipped": "finished"}.get(test_status, test_status),
        "verdict": numbers.get("sentence"),
        "visitors": {"current_version": numbers["now"]["visitors"], "new_version": numbers["new"]["visitors"],
                     "total": numbers["now"]["visitors"] + numbers["new"]["visitors"]},
        "split": "even" if numbers.get("split_ok", True) else "uneven, so don't trust the numbers yet",
        "visitors_still_arriving": f"{rounds['sent']} of {rounds['total']} rounds in" if arriving else None,
        "time_to_clear_estimate": (numbers.get("outlook") or {}).get("text"),
        "metrics": metrics,
        "states_mean": STATES_MEAN,
        "cannot_tell": CANNOT_TELL,
    }


def snapshot(numbers: dict) -> dict:
    """One point for the charts: where every metric stood at this recalculation."""
    return {"at": numbers.get("as_of"), "visitors_now": numbers["now"]["visitors"], "visitors_new": numbers["new"]["visitors"],
            "metrics": [{"now": m["now"]["per_visitor"], "new": m["new"]["per_visitor"], "chance_to_win": m["chance_to_win"],
                         "lift": m["lift"], "lift_low": m["lift_low"], "lift_high": m["lift_high"]} for m in numbers.get("metrics", [])]}


def _wiring(m: dict) -> str:
    ev = m["event"]
    return {
        "occurrence": f"trackEvent('{ev}') when it happens (counted once per visitor)",
        "count": f"trackEvent('{ev}') every time it happens",
        "sum": f"trackEvent('{ev}', {{ value: <the number> }}) each time (the numbers are added up)",
        "mean": f"trackEvent('{ev}', {{ value: <the number> }}) each time (the numbers are averaged)",
    }[m["kind"]]


class ExperimentTools:
    def __init__(self, db: DB, fs: Flagsmith | None):
        self.db, self.fs = db, fs
        self.simulated: dict[str, float] = {}   # chat id → when visitors were last sent
        self.sending: set[str] = set()
        self.activity = None  # watcher.Activity, set by main: says in the chat what happens in Flagsmith
        self.arriving: dict[str, dict] = {}  # chat id → the round being sent right now: {"round", "done", "of"}

    def _note(self, chat_id: str, text: str) -> None:
        if self.activity:
            try:
                self.activity.note(chat_id, "flagsmith", text)
            except Exception as err:  # a note must never break the tool itself
                print(f"activity note: {err!r}")

    def _need(self) -> Flagsmith:
        if not self.fs:
            raise ValueError("Flagsmith isn't set up on this server (FLAGSMITH_API_KEY / FLAGSMITH_PROJECT_ID)")
        return self.fs

    def _chat(self, chat_id: str) -> tuple[dict, dict]:
        chat = self.db.chat(chat_id)
        if not chat:
            raise ValueError("this tool only works inside a Twig chat")
        return chat, self.db.project(chat["project"])

    @staticmethod
    def metrics_of(exp: dict) -> list[dict]:
        """A test's metrics; tests made before metrics were chosen count their one event."""
        return exp.get("metrics") or [{"event": exp["event"], "kind": "occurrence", "better": "more", "role": "goal",
                                       "label": exp["event"].replace("_", " "), "metric_id": exp["metric_id"]}]

    async def environment(self, project: dict, chat: dict) -> dict:
        """The app project's Flagsmith environment: reuse the one its repo is bound to, else create one."""
        known = self.db.flagsmith_env(project["slug"])
        if known:
            return known
        fs = self._need()
        envs = await fs.environments()
        bound = Path(chat["directory"]) / "flagsmith.json"  # the Flagsmith CLI's binding file
        env = None
        if bound.exists():
            try:
                cfg = json.loads(bound.read_text(encoding="utf-8"))
                env = next((e for e in envs if e["api_key"] == cfg.get("environment") and cfg.get("project") == fs.project_id), None)
            except ValueError:
                env = None
        env = env or next((e for e in envs if e["name"] == project["slug"]), None) or await fs.create_environment(project["slug"])
        self.db.set_flagsmith_env(project["slug"], env["id"], env["api_key"])
        return self.db.flagsmith_env(project["slug"])

    # ------------------------------------------------------------ tools

    def _others(self, chat: dict, project: dict) -> list[dict]:
        return [{"test": o["title"] or o["flag"], "flag": o["flag"]} for o in self.db.running_experiments(project["slug"], chat["id"])]

    async def setup_experiment(self, chat_id: str, args: dict) -> dict:
        chat, project = self._chat(chat_id)
        fs = self._need()
        short = re.sub(r"[^a-z0-9_]", "_", str(args.get("flag") or "").lower()).strip("_")
        variant = re.sub(r"[^a-z0-9_]", "_", str(args.get("variant") or "new").lower()).strip("_") or "new"
        if not FLAG_NAME.match(short) or variant == "control":
            raise ValueError("give a short flag name (letters, numbers, _) and a variant key other than 'control'")
        metrics = normalize_metrics(args.get("metrics"), args.get("event"))
        existing = self.db.experiment(chat_id)
        if existing and existing["status"] in ("running", "shipped"):
            raise ValueError("this chat's test has already started; start a new chat for another test")
        self._note(chat_id, "Setting up the test in Flagsmith")
        env = await self.environment(project, chat)
        self._note(chat_id, "Connected to this project's environment in Flagsmith")
        flag = f"{re.sub(r'[^a-z0-9]', '_', project['slug'])}__{short}"[:60]  # flags are shared across environments
        found = await fs.feature(flag)
        feature = found or await fs.create_feature(flag, f"Twig: {chat.get('title') or short}")
        self._note(chat_id, "Using the feature flag from before" if found else "Created a feature flag for this change")
        option = next((o for o in feature.get("multivariate_options", []) if o.get("key") == variant), None)
        if not option:
            option = await fs.add_variation(feature["id"], variant)
        self._note(chat_id, "Added the new version to the flag, next to the current one")
        for m in metrics:
            m["metric_id"] = await fs.metric_for(env["environment_key"], m["event"], m["kind"], "down" if m["better"] == "less" else "up")
        goal = metrics[0]
        watch = [m["label"] for m in metrics[1:]]
        self._note(chat_id, f"Counting {goal['label']} as the main goal" + (f", keeping an eye on {', '.join(watch)}" if watch else ""))
        self.db.save_experiment(chat_id, flag=flag, feature_id=feature["id"], variant_key=variant, variation_id=option["id"],
                                event=goal["event"], metric_id=goal["metric_id"], metrics=metrics, status="ready",
                                experiment_id=None)  # a new setup starts a new experiment, never an old one
        self._note(chat_id, "Test ready. Visitors see nothing new until it starts")
        others = self._others(chat, project)
        return {
            **({"already_running": others, "before_you_build": (
                "Other tests are running on this site right now (listed in already_running). Two tests on the same part of a "
                "page spoil each other's numbers. If this change touches what one of them changes, say so in one sentence, "
                "name that test, and ask whether they want to finish it first (in its own chat) or run both anyway.")} if others else {}),
            "kind": "experiment", "state": "ready", "flag": flag, "variant": variant, "event": goal["event"],
            "metrics": [{"label": m["label"], "role": m["role"]} for m in metrics],
            "environment_key": env["environment_key"],
            "how_to_wire_it": (
                f"Use @flagsmith/flagsmith (JS/React) with environmentID '{env['environment_key']}' (a public client key; "
                "fine to put in the code), a stable visitor identity, and enableEvents: true. Read the flag with "
                f"getExperimentFlag('{flag}'): when its .variant is '{variant}', show the new version; otherwise the current one. "
                "Send these events from both versions: " + "; ".join(_wiring(m) for m in metrics) + ". "
                f"For previews, show the new version when the URL has ?variant={variant}, straight away: read the URL before "
                "anything else and don't wait for Flagsmith to load in that case (previews are taken where Flagsmith may be slow "
                "or unreachable). Without the URL setting, never leave the page empty while Flagsmith loads: show the current "
                "version until the flag arrives. Then call show_preview with query "
                f"'?variant={variant}' and check the new version appears in it."
            ),
        }

    async def start_experiment(self, chat_id: str, args: dict) -> dict:
        chat, project = self._chat(chat_id)
        fs = self._need()
        exp = self.db.experiment(chat_id)
        if not exp:
            raise ValueError("call setup_experiment first")
        metrics = self.metrics_of(exp)
        labels = [{"label": m["label"], "role": m["role"]} for m in metrics]
        others = self._others(chat, project)
        if others and exp["status"] != "running" and not args.get("also_running_ok"):
            names = "; ".join(f"\u201c{o['test']}\u201d" for o in others)
            return {"error": f"Another test is already running on this site: {names}. If it changes the same thing, its numbers "
                             "and this test's would mix. Finish it first in its own chat, or say to run both anyway.",
                    "plain": True, "already_running": others}
        if exp["status"] == "running":
            return {"kind": "experiment", "state": "running", "flag": exp["flag"], "variant": exp["variant_key"], "event": exp["event"], "metrics": labels}
        env = await self.environment(project, chat)
        hypothesis = str(args.get("hypothesis") or f"The new version gets more {exp['event']}.")[:500]
        directions = [(m["metric_id"], ("decrease" if m["better"] == "less" else "increase") if m["role"] == "goal"
                       else ("not_increase" if m["better"] == "less" else "not_decrease")) for m in metrics]
        # Safe to retry: the experiment's id is saved as soon as Flagsmith creates it, so if starting fails
        # (or the call is cut off) the next try starts that same experiment instead of creating a second one,
        # which Flagsmith refuses (one experiment per flag).
        experiment_id = exp.get("experiment_id")
        if not experiment_id:
            made = await fs.create_experiment(env["environment_key"], exp["feature_id"], exp["variation_id"], directions,
                                              chat.get("title") or exp["flag"], hypothesis)
            experiment_id = made["id"]
            self.db.save_experiment(chat_id, experiment_id=experiment_id)
            self._note(chat_id, "Created the experiment in Flagsmith")
        await fs.start(env["environment_key"], experiment_id)
        self.db.save_experiment(chat_id, status="running")
        self._note(chat_id, "Test started: half of visitors now see the new version")
        return {"kind": "experiment", "state": "running", "flag": exp["flag"], "variant": exp["variant_key"], "event": exp["event"],
                "hypothesis": hypothesis, "split": 50, "metrics": labels}

    async def _send_round(self, chat_id: str) -> dict | None:
        """Send the next planned round of simulated visitors; None when none is due."""
        chat, project = self._chat(chat_id)
        exp = self.db.experiment(chat_id)
        plan = (exp or {}).get("rounds") or {}
        if not exp or exp["status"] != "running" or plan.get("sent", 0) >= plan.get("total", 0) or chat_id in self.sending:
            return None
        self.sending.add(chat_id)
        try:
            env = await self.environment(project, chat)
            loop = asyncio.get_running_loop()
            arriving = {"round": plan["sent"] + 1, "done": 0, "of": plan["per_round"], "pushed": 0.0}
            self.arriving[chat_id] = arriving

            def on_visit(done: int) -> None:  # runs in the sender's thread
                arriving["done"] = done
                if self.activity and (time.monotonic() - arriving["pushed"] > 1 or done == arriving["of"]):
                    arriving["pushed"] = time.monotonic()  # about once a second: the open chat's bar moves live
                    loop.call_soon_threadsafe(self.activity.bus.publish, chat_id, {"type": "le.activity"})

            try:
                seen = await asyncio.to_thread(simulate, env["environment_key"], exp["flag"], self.metrics_of(exp),
                                               plan["per_round"], plan["effect"], f"sim-{uuid.uuid4().hex[:6]}", on_visit)
            finally:
                self.arriving.pop(chat_id, None)
            self.simulated[chat_id] = time.monotonic()
            plan = {**plan, "sent": plan["sent"] + 1, "next_at": time.time() + ROUND_GAP, "last_at": time.time()}
            self.db.save_experiment(chat_id, rounds=plan)
            now, new = seen.get("control", {}).get("visitors", 0), seen.get(exp["variant_key"], {}).get("visitors", 0)
            self._note(chat_id, f"Round {plan['sent']} of {plan['total']} sent to Flagsmith: {now + new} visitors "
                                f"({now} saw the current version, {new} the new one)")
            return {"seen": seen, "plan": plan}
        finally:
            self.sending.discard(chat_id)

    async def send_due_rounds(self, chat_id: str) -> bool:
        """The watcher's part: send a round when its time has come. True when one was sent."""
        plan = (self.db.experiment(chat_id) or {}).get("rounds") or {}
        if plan.get("sent", 0) < plan.get("total", 0) and time.time() >= plan.get("next_at", 0):
            return bool(await self._send_round(chat_id))
        return False

    async def simulate_visitors(self, chat_id: str, args: dict) -> dict:
        exp = self.db.experiment(chat_id)
        if not exp or exp["status"] != "running":
            raise ValueError("start the experiment first")
        visitors = max(50, min(int(args.get("visitors") or 400), 2000))
        rounds = max(1, min(int(args.get("rounds") or 4), 6))
        effect = {"control": float(args.get("current_rate") or 0.10), exp["variant_key"]: float(args.get("new_rate") or 0.13)}
        self.db.save_experiment(chat_id, rounds={"total": rounds, "sent": 0, "per_round": max(10, visitors // rounds),
                                                 "effect": effect, "next_at": 0, "started_at": time.time()})
        self._note(chat_id, f"Sending {visitors} pretend visitors in {rounds} rounds, about {round(ROUND_GAP / 60)} minutes apart")
        first = await self._send_round(chat_id)
        seen, plan = (first or {}).get("seen", {}), (first or {}).get("plan", {"sent": 0, "total": rounds})
        left = plan["total"] - plan["sent"]
        return {"kind": "visitors", "sent": plan.get("per_round", 0) * plan["sent"], "planned": visitors, "simulated": True,
                "round": plan["sent"], "rounds": plan["total"], "minutes_left": math.ceil(left * ROUND_GAP / 60) + 1,
                "now": seen.get("control", {"visitors": 0, "conversions": 0}),
                "new": seen.get(exp["variant_key"], {"visitors": 0, "conversions": 0})}

    def rounds_state(self, exp: dict) -> dict | None:
        plan = exp.get("rounds") or {}
        if not plan.get("total"):
            return None
        left = plan["total"] - plan.get("sent", 0)
        return {"sent": plan.get("sent", 0), "total": plan["total"],
                "next_in_minutes": max(1, math.ceil((plan.get("next_at", 0) - time.time()) / 60)) if left else None}

    async def latest(self, chat_id: str, wait_to_settle: bool) -> dict | None:
        """The test's numbers, recalculated by Flagsmith when allowed.

        Flagsmith allows one recalculation every 5 minutes and records when it was asked; its
        record (not ours) decides, so restarts don't matter. With wait_to_settle False (the
        background watcher) it returns None instead of waiting for fresh visitors' events.
        """
        chat, project = self._chat(chat_id)
        fs = self._need()
        exp = self.db.experiment(chat_id)
        if not exp or not exp.get("experiment_id"):
            raise ValueError("there's no running test in this chat yet")
        env = await self.environment(project, chat)
        key, eid = env["environment_key"], exp["experiment_id"]
        raw = await fs.results(key, eid, refresh=False)
        asked = _when((raw.get("results") or {}).get("refresh_requested_at"))
        since = (datetime.now(timezone.utc) - asked).total_seconds() if asked else None
        can_refresh = exp["status"] == "running" and (since is None or since >= REFRESH_EVERY + 2)
        if can_refresh:
            # don't spend it before the latest visitors' events have reached Flagsmith
            wait = SETTLE - (time.monotonic() - self.simulated.get(chat_id, -SETTLE))
            if wait > 0:
                if not wait_to_settle:
                    return None
                await asyncio.sleep(wait)
            before = (raw.get("results") or {}).get("as_of")
            if await fs.refresh(key, eid):
                for _ in range(15):  # the recalculation lands a few seconds later
                    await asyncio.sleep(2)
                    raw = await fs.results(key, eid, refresh=False)
                    if (raw.get("results") or {}).get("as_of") != before:
                        break
            since = 0
            asked = datetime.now(timezone.utc)
        numbers = summarize(raw, exp["variant_key"], self.metrics_of(exp))
        history = list(exp.get("history") or [])
        if numbers["as_of"] and numbers["now"]["visitors"] + numbers["new"]["visitors"] and (not history or history[-1]["at"] != numbers["as_of"]):
            history = (history + [snapshot(numbers)])[-HISTORY_MAX:]
        # estimates from the same numbers: time until it's clear, and money for "total" metrics with a currency
        if exp["status"] == "running":
            numbers["outlook"] = outlook(numbers, history)
        simulated = bool((exp.get("rounds") or {}).get("total"))
        for m in numbers["metrics"]:
            m["money"] = money(m, history, real_traffic=not simulated)
        next_minutes = max(1, math.ceil((REFRESH_EVERY - (since or 0)) / 60))
        checked_at = asked.timestamp() if asked else None
        self.db.save_experiment(chat_id, results={**numbers, "next_update_minutes": next_minutes, "checked_at": checked_at}, history=history)
        if can_refresh:
            total = numbers["now"]["visitors"] + numbers["new"]["visitors"]
            chance = numbers.get("chance_to_win")
            self._note(chat_id, f"Flagsmith recalculated the numbers: {total:,} visitors so far"
                                + (f", new version {round(chance * 100)}% likely to be better" if chance is not None and total else ""))
        # "test" (not "status"): a card's own status is its tool call's state
        rounds = self.rounds_state(exp)
        return {"kind": "results", "flag": exp["flag"], "event": exp["event"], "test": exp["status"],
                "updated_now": can_refresh, "next_update_minutes": next_minutes, "rounds": rounds, **numbers,
                "facts": fact_sheet(numbers, exp["status"], rounds)}  # for the agent; the person sees the card

    async def show_results(self, chat_id: str, args: dict) -> dict:
        return await self.latest(chat_id, wait_to_settle=True)

    async def explain_results(self, chat_id: str, args: dict) -> dict:
        """The fact sheet, for questions about the results ("how much did X move?", "why did Y drop?")."""
        exp = self.db.experiment(chat_id)
        if not exp or not exp.get("experiment_id"):
            raise ValueError("there's no test with results in this chat yet")
        # the latest numbers without waiting; if a recalculation is due but events are still settling, wait for it
        return await self.latest(chat_id, wait_to_settle=False) or await self.latest(chat_id, wait_to_settle=True)

    async def send_report(self, chat_id: str, args: dict) -> dict:
        """A PDF of the test's results for the person to download (made when they open it, so it's current)."""
        chat, _ = self._chat(chat_id)
        if not self.db.experiment(chat_id):
            raise ValueError("there's no test in this chat yet, so there's nothing to report")
        return {"kind": "report", "url": f"/api/chats/{chat_id}/report.pdf", "title": f"{chat.get('title') or 'Test'}: results"}

    async def ship_winner(self, chat_id: str, args: dict) -> dict:
        chat, project = self._chat(chat_id)
        fs = self._need()
        exp = self.db.experiment(chat_id)
        if not exp or exp["status"] != "running":
            raise ValueError("there's no running test to finish")
        winner = "new" if str(args.get("winner") or "new").lower() in ("new", exp["variant_key"]) else "current"
        env = await self.environment(project, chat)
        await fs.complete(env["environment_key"], exp["experiment_id"], exp["variation_id"] if winner == "new" else None)
        plan = exp.get("rounds") or {}
        self.db.save_experiment(chat_id, status="shipped", rounds={**plan, "total": plan.get("sent", 0)} if plan else None)
        self._note(chat_id, "Test finished in Flagsmith: " + ("the new version now goes to every visitor" if winner == "new"
                                                              else "every visitor keeps the current version"))
        return {"kind": "shipped", "winner": winner, "flag": exp["flag"],
                "next": "The winner now goes to everyone. Remove the losing version from the code and publish again."}

    def experiment_card(self, chat_id: str) -> dict | None:
        """What the dashboard and rail need about this chat's test (present.experiment picks what the person sees)."""
        exp = self.db.experiment(chat_id)
        if not exp:
            return None
        return {"flag": exp["flag"], "variant": exp["variant_key"], "event": exp["event"], "status": exp["status"],
                "results": exp["results"], "updated_at": exp["updated_at"],
                "metrics": [{"label": m["label"], "kind": m["kind"], "role": m["role"], "better": m["better"]} for m in self.metrics_of(exp)],
                "history": exp.get("history") or [], "rounds": self.rounds_state(exp)}

    def project_dashboard_url(self, project: str) -> str | None:
        """A project's tests on Flagsmith's own dashboard (read-only, anyone); None before its first test."""
        env = self.db.flagsmith_env(project) if self.fs else None
        return experiment_url(self.fs.project_id, env["environment_key"], None) if env else None

    def status(self, chat_id: str) -> dict | None:
        """The live Flagsmith panel: where the test stands, what happens next and when, how long until it's
        done, and everything that happened so far (newest first)."""
        log = [a for a in self.db.activity(chat_id) if a["source"] == "flagsmith"]
        exp = self.db.experiment(chat_id)
        if not log and not exp:
            return None
        now = time.time()
        out = {"source": "flagsmith", "log": [{"at": a["at"], "text": a["text"]} for a in log[-40:]][::-1],
               "next": [], "progress": None, "eta": None, "started_at": log[0]["at"] if log else None}
        last = log[-1]["text"] if log else ""
        if last.startswith(FAILED):
            out.update(state="failed", headline=last)
            return out
        if not exp:
            out.update(state="working", headline="Setting up the test in Flagsmith")
            return out
        env = self.db.flagsmith_env(self.db.chat(chat_id)["project"]) if self.fs else None
        if env:  # this test on Flagsmith's own dashboard, read-only for anyone (flagsmith_dashboard.py)
            out["dashboard_url"] = experiment_url(self.fs.project_id, env["environment_key"], exp.get("experiment_id"))
        if exp["status"] == "ready":
            out.update(state="waiting", headline="Test ready in Flagsmith. It starts when you say so", can_start=True)
            return out
        if exp["status"] == "shipped":
            out.update(state="done", headline="Test finished in Flagsmith")
            return out

        plan = exp.get("rounds") or {}
        checked = (exp.get("results") or {}).get("checked_at")
        total, sent = plan.get("total", 0), plan.get("sent", 0)
        last_at = plan.get("last_at")
        # the watcher asks Flagsmith once its 5 minutes are up and the newest visitors' events have landed
        next_check = max((checked or 0) + REFRESH_EVERY + 2, (last_at or 0) + SETTLE, now) if (checked or last_at) else None
        if not total:  # real visitors: no end time, just the next update
            out.update(state="waiting", headline="Test running in Flagsmith, counting real visitors")
            if next_check:
                out["next"].append({"label": "Next update from Flagsmith", "at": next_check})
            return out

        per_round = plan.get("per_round", 0)
        live = self.arriving.get(chat_id)
        out["progress"] = {"done": per_round * sent + (live["done"] if live else 0), "total": per_round * total,
                           "label": "visitors in", "rounds_done": sent, "rounds": total}
        if live:  # a round is arriving right now
            out["arriving"] = {"round": live["round"], "rounds": total, "done": live["done"], "of": live["of"]}
        if sent < total:
            visitors_in = plan.get("next_at", now) + (total - sent - 1) * ROUND_GAP
            out["next"].append({"label": f"Round {sent + 1} of {total}", "at": max(plan.get("next_at", now), now)})
        else:
            visitors_in = last_at or now
        final_known = sent >= total and checked and last_at and checked >= last_at + SETTLE - 5
        if final_known:
            out.update(state="waiting", headline="All visitors are in and Flagsmith has the final numbers. Pick the winner when you're ready")
            return out
        if next_check:
            out["next"].append({"label": "Next update from Flagsmith", "at": next_check})
        final_at = max(visitors_in + SETTLE, (checked or 0) + REFRESH_EVERY + 2) + 20  # +20: the watcher's look and the recalculation
        out["eta"] = {"visitors_in_at": visitors_in, "final_at": final_at}
        out.update(state="working", headline="Sending visitors through the test in Flagsmith" if sent < total
                   else "All visitors are in. Waiting for Flagsmith's final numbers")
        return out

    def _logged(self, fn, failed: str):
        """A tool that says in the chat when it couldn't finish (the card shows the reason)."""
        async def run(chat_id: str, args: dict) -> dict:
            try:
                return await fn(chat_id, args)
            except Exception:
                self._note(chat_id, failed)
                raise
        return run

    def mcp_tools(self) -> list[mcp_server.Tool]:
        T = mcp_server.Tool
        metric = {"type": "object", "properties": {
            "event": {"type": "string", "description": "The event the site sends, snake_case, e.g. \"signup_completed\"."},
            "kind": {"type": "string", "enum": list(KINDS), "description":
                     "occurrence = did the visitor do it (yes/no); count = how many times; sum = total of a number sent "
                     "with the event (e.g. order value); mean = average of that number."},
            "better": {"type": "string", "enum": ["more", "less"], "description": "Whether more or less is better. Default more."},
            "label": {"type": "string", "description": "What the person picked, in their words, e.g. \"Signups\"."},
            "typical_value": {"type": "number", "description": "sum/mean only: a typical value, for simulated visitors."},
            "unit": {"type": "string", "description": "sum/mean of money only: the currency symbol, e.g. \"$\". Gives a per-month estimate."},
            "rate": {"type": "number", "description": "Watch-outs only: share of visitors who send it, for simulated visitors."},
        }, "required": ["event", "kind", "label"]}
        return [
            T("setup_experiment",
              "Prepare an A/B test in Flagsmith for this change: a flag with the current version and a new one, and what to count "
              "(the metrics the person picked: the main goal first, then up to three watch-outs that mustn't get worse). "
              "Call it before building the new version; it returns exactly how to wire the code.",
              {"type": "object", "properties": {
                  "flag": {"type": "string", "description": "Short snake_case name for what's tested, e.g. \"short_form\"."},
                  "variant": {"type": "string", "description": "Key for the new version, e.g. \"short\"."},
                  "metrics": {"type": "array", "minItems": 1, "maxItems": MAX_METRICS, "items": metric},
              }, "required": ["flag", "variant", "metrics"]},
              self._logged(self.setup_experiment, "Couldn't finish setting up the test in Flagsmith")),
            T("start_experiment",
              "Start the test: half of visitors get the new version, and Flagsmith starts counting. Only after the person approves.",
              {"type": "object", "properties": {
                  "hypothesis": {"type": "string", "description": "One plain sentence: what should improve and why."},
                  "also_running_ok": {"type": "boolean", "description":
                                      "Only true after the person said to run this test alongside the ones already running on the site."}}},
              self._logged(self.start_experiment, "Couldn't start the test in Flagsmith")),
            T("simulate_visitors",
              "Send simulated visitors through the running test (this demo has no real traffic), in rounds a few minutes apart "
              "so the results build up over time like real traffic. Use when the person asks to see it in action.",
              {"type": "object", "properties": {
                  "visitors": {"type": "integer", "description": "How many in total, 50-2000. Default 400."},
                  "rounds": {"type": "integer", "description": "How many rounds, 1-6, about 5 minutes apart. Default 4."},
                  "current_rate": {"type": "number", "description": "Share of current-version visitors who reach the goal. Default 0.10."},
                  "new_rate": {"type": "number", "description": "Share of new-version visitors who reach the goal. Default 0.13."},
              }},
              self._logged(self.simulate_visitors, "Couldn't send the visitors to Flagsmith")),
            T("show_results",
              "Get the test's latest numbers from Flagsmith. The app shows them; you sum them up in a sentence.",
              {"type": "object", "properties": {}},
              self.show_results),
            T("explain_results",
              "Answer a question about the test's results (how much something moved, which version is ahead, why something "
              "did badly). Returns a fact sheet computed from Flagsmith: every metric per version, the change and its likely "
              "range, the chance the new version is better, each metric's state, visitors and the split, and what the test "
              "can't tell. Quote only numbers from it, as written; never work numbers out yourself.",
              {"type": "object", "properties": {"question": {"type": "string", "description": "What they asked, in their words."}}},
              self.explain_results),
            T("send_report",
              "Make a PDF report of this test's results (verdict, every metric, the chance over time, estimates, what it "
              "can't tell) for the person to download or share. Use when they ask for a report, a PDF or something to send on.",
              {"type": "object", "properties": {}},
              self.send_report),
            T("ship_winner",
              "Finish the test and send the winning version to every visitor. Only when the person clearly says to.",
              {"type": "object", "properties": {"winner": {"type": "string", "enum": ["new", "current"]}}, "required": ["winner"]},
              self._logged(self.ship_winner, "Couldn't finish the test in Flagsmith")),
        ]
