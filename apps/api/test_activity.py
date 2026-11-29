"""The live status a chat shows while Twig works in the background: the Flagsmith test and the live link's build."""
import asyncio
import time

import pytest

from experiment_tools import REFRESH_EVERY, ROUND_GAP, SETTLE, ExperimentTools
from watcher import Activity


class Bus:
    def __init__(self):
        self.sent = []

    def publish(self, chat_id, payload):
        self.sent.append((chat_id, payload))


class DB:
    def __init__(self):
        self.exp = None
        self.log = []

    def chat(self, _):
        return {"id": "c1", "project": "p", "directory": ".", "user_email": "a@b.c"}

    def project(self, _):
        return {"slug": "p"}

    def experiment(self, _):
        return dict(self.exp) if self.exp else None

    def save_experiment(self, _, **fields):
        self.exp = {**(self.exp or {}), **fields}

    def flagsmith_env(self, _):
        return {"environment_key": "k"}

    def add_activity(self, chat_id, source, text, at):
        self.log.append({"source": source, "text": text, "at": at})

    def activity(self, _, limit=200):
        return self.log[-limit:]


def tools_with_log():
    db, bus = DB(), Bus()
    tools = ExperimentTools(db, fs=None)
    tools.activity = Activity(db, bus)
    return db, bus, tools


def test_each_round_is_said_in_the_chat_and_pushed(monkeypatch):
    monkeypatch.setattr("experiment_tools.simulate", lambda env, flag, metrics, n, effect, prefix, on_visit=None:
                        {"control": {"visitors": n // 2, "conversions": 1}, "short": {"visitors": n // 2, "conversions": 2}})
    db, bus, tools = tools_with_log()
    db.exp = {"status": "running", "flag": "f", "variant_key": "short", "event": "e", "metric_id": 1, "rounds": None}
    asyncio.run(tools.simulate_visitors("c1", {"visitors": 400, "rounds": 4}))
    texts = [a["text"] for a in db.log]
    assert texts[0].startswith("Sending 400 pretend visitors in 4 rounds")
    assert texts[1] == "Round 1 of 4 sent to Flagsmith: 100 visitors (50 saw the current version, 50 the new one)"
    assert bus.sent and all(p == {"type": "le.activity"} for _, p in bus.sent)


def test_the_status_says_when_the_run_finishes():
    db, _, tools = tools_with_log()
    t = time.time()
    db.add_activity("c1", "flagsmith", "Test started: half of visitors now see the new version", t - 10)
    db.exp = {"status": "running", "variant_key": "short", "event": "e",
              "rounds": {"total": 4, "sent": 1, "next_at": t + ROUND_GAP, "last_at": t, "per_round": 100}, "results": None}
    st = tools.status("c1")
    assert st["state"] == "working"
    assert st["progress"] == {"done": 100, "total": 400, "label": "visitors in", "rounds_done": 1, "rounds": 4}
    assert "arriving" not in st  # nothing is being sent this moment
    # 3 more rounds, 5 min 20 s apart: all visitors in about 16 minutes from now, the final numbers a minute after
    assert st["eta"]["visitors_in_at"] == pytest.approx(t + 3 * ROUND_GAP, abs=1)
    assert st["eta"]["final_at"] == pytest.approx(t + 3 * ROUND_GAP + SETTLE + 20, abs=1)
    assert st["next"][0]["label"] == "Round 2 of 4"
    assert st["log"][0]["text"].startswith("Test started")  # newest first


def test_once_flagsmith_has_counted_every_round_the_run_is_over():
    db, _, tools = tools_with_log()
    t = time.time()
    db.exp = {"status": "running", "variant_key": "short", "event": "e",
              "rounds": {"total": 4, "sent": 4, "next_at": t + 100, "last_at": t - 200}, "results": {"checked_at": t - 200 + SETTLE}}
    st = tools.status("c1")
    assert st["state"] == "waiting" and st["eta"] is None and "final numbers" in st["headline"]
    db.exp["results"] = {"checked_at": t - 400}  # checked before the last round landed: one more update to come
    st = tools.status("c1")
    assert st["state"] == "working" and st["eta"]["final_at"] >= t - 200 + SETTLE
    assert st["next"][-1]["at"] == pytest.approx(max(t - 400 + REFRESH_EVERY + 2, t - 200 + SETTLE, t), abs=2)


def test_a_failed_step_shows_as_failed():
    db, _, tools = tools_with_log()
    tools._note("c1", "Setting up the test in Flagsmith")

    async def broken(chat_id, args):
        raise RuntimeError("nope")

    with pytest.raises(RuntimeError):
        asyncio.run(tools._logged(broken, "Couldn't finish setting up the test in Flagsmith")("c1", {}))
    st = tools.status("c1")
    assert st["state"] == "failed" and st["headline"] == "Couldn't finish setting up the test in Flagsmith"


def test_no_status_before_anything_happened():
    _, _, tools = tools_with_log()
    assert tools.status("c1") is None


def test_a_round_being_sent_shows_live_in_the_status():
    db, _, tools = tools_with_log()
    t = time.time()
    db.exp = {"status": "running", "variant_key": "short", "event": "e",
              "rounds": {"total": 4, "sent": 1, "next_at": t, "last_at": t - ROUND_GAP, "per_round": 100}, "results": None}
    tools.arriving["c1"] = {"round": 2, "done": 37, "of": 100, "pushed": 0}
    st = tools.status("c1")
    assert st["progress"]["done"] == 137 and st["arriving"] == {"round": 2, "rounds": 4, "done": 37, "of": 100}
