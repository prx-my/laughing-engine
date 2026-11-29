"""Turning Flagsmith's results into plain numbers (payload shape from the spike, docs/flagsmith.md)."""
import json

from experiment_tools import summarize


def payload(n_now, c_now, n_new, c_new, chance, srm=None):
    return {"results": {"as_of": "2026-11-29T10:00:00Z", "is_final": False, "payload": {
        "srm_p_value": srm,
        "metrics": [{
            "variants": {"control": {"n": n_now, "sum": c_now}, "short": {"n": n_new, "sum": c_new}},
            "inference": {"short": {"lift": 0.5, "ci_low": 0.1, "ci_high": 0.9, "chance_to_win": chance}},
            "conversions_timeseries": {"points": [{"bucket": "2026-11-29T09:00:00Z", "converted_identities": {"control": c_now, "short": c_new}}]},
        }],
        "exposures_timeseries": {"points": [{"bucket": "2026-11-29T09:00:00Z", "new_identities": {"control": n_now, "short": n_new}}]},
    }}}


def test_clear_winner():
    s = summarize(payload(300, 30, 300, 60, 0.99), "short")
    assert s["badge"] == "winner"
    assert s["now"] == {"visitors": 300, "conversions": 30, "rate": 0.1}
    assert s["new"]["rate"] == 0.2
    assert s["lift"] == 0.5 and s["chance_to_win"] == 0.99
    assert s["conversions_over_time"] == [{"at": "2026-11-29T09:00:00Z", "now": 30, "new": 60}]


def test_too_few_visitors_is_still_collecting():
    assert summarize(payload(20, 2, 25, 5, 0.97), "short")["badge"] == "collecting"


def test_leaning_and_tied():
    assert summarize(payload(300, 30, 300, 38, 0.85), "short")["badge"] == "leaning"
    assert summarize(payload(300, 30, 300, 31, 0.55), "short")["badge"] == "tied"


def test_lopsided_split_is_not_trusted():
    s = summarize(payload(300, 30, 300, 60, 0.99, srm=0.001), "short")
    assert s["badge"] == "untrusted" and s["split_ok"] is False


def test_empty_results():
    s = summarize({"results": None}, "short")
    assert s["badge"] == "collecting" and s["now"]["rate"] is None


# ---------------------------------------------------------------- several metrics, rounds, snapshots

import asyncio  # noqa: E402

import pytest  # noqa: E402

import present  # noqa: E402
from experiment_tools import ExperimentTools, normalize_metrics, snapshot  # noqa: E402


def two_metrics(watch_low, watch_high):
    return {"results": {"as_of": "2026-11-29T10:05:00Z", "payload": {"metrics": [
        {"metric_id": 7, "variants": {"control": {"n": 300, "sum": 30}, "short": {"n": 300, "sum": 60}},
         "inference": {"short": {"lift": 1.0, "ci_low": 0.4, "ci_high": 1.6, "chance_to_win": 0.99}}},
        {"metric_id": 9, "variants": {"control": {"n": 300, "sum": 1200.0}, "short": {"n": 300, "sum": 900.0}},
         "inference": {"short": {"lift": -0.25, "ci_low": watch_low, "ci_high": watch_high, "chance_to_win": 0.02}}},
    ]}}}


METRICS = [{"event": "signup_completed", "kind": "occurrence", "better": "more", "role": "goal", "label": "Signups", "metric_id": 7},
           {"event": "order_paid", "kind": "sum", "better": "more", "role": "watch", "label": "Money spent", "metric_id": 9}]


def test_each_metric_is_summed_up_and_a_worse_watch_out_is_called_out():
    s = summarize(two_metrics(-0.4, -0.1), "short", METRICS)
    assert [m["label"] for m in s["metrics"]] == ["Signups", "Money spent"]
    assert s["metrics"][1]["now"] == {"visitors": 300, "total": 1200.0, "per_visitor": 4.0}
    assert s["metrics"][1]["state"] == "worse"
    assert s["badge"] == "careful" and "Money spent got worse" in s["sentence"]
    assert summarize(two_metrics(-0.4, 0.2), "short", METRICS)["badge"] == "winner"  # unclear isn't worse


def test_metric_choices_are_checked():
    ok = normalize_metrics([{"event": "signup_completed", "kind": "occurrence", "label": "Signups"},
                            {"event": "order_paid", "kind": "sum", "label": "Money", "typical_value": 40}])
    assert [m["role"] for m in ok] == ["goal", "watch"] and ok[1]["typical_value"] == 40.0
    assert normalize_metrics(None, "signup_completed")[0]["kind"] == "occurrence"  # older calls: one event
    with pytest.raises(ValueError):
        normalize_metrics([{"event": "x y", "kind": "median"}])


def test_snapshots_and_rounds_reach_the_person_without_keys():
    s = summarize(two_metrics(-0.4, -0.1), "short", METRICS)
    shown = present.experiment({"event": "signup_completed", "status": "running", "updated_at": "now", "flag": "secret_flag",
                                "results": s, "metrics": [{**m, "event": "secret_event"} for m in METRICS],
                                "history": [snapshot(s)], "rounds": {"sent": 2, "total": 4, "next_in_minutes": 3, "effect": {"x": 1}}})
    blob = json.dumps(shown)
    assert "secret" not in blob and "metric_id" not in blob and "effect" not in blob
    assert shown["history"][0]["metrics"][0]["chance_to_win"] == 0.99
    assert shown["rounds"] == {"sent": 2, "total": 4, "next_in_minutes": 3}


class FakeDB:
    def __init__(self):
        self.exp = {"status": "running", "flag": "f", "variant_key": "short", "event": "e", "metric_id": 1, "rounds": None}

    def chat(self, _):
        return {"id": "c1", "project": "p", "directory": "."}

    def project(self, _):
        return {"slug": "p"}

    def experiment(self, _):
        return dict(self.exp)

    def save_experiment(self, _, **fields):
        self.exp.update(fields)

    def flagsmith_env(self, _):
        return {"environment_key": "k"}


def test_visitors_arrive_in_rounds(monkeypatch):
    sent = []
    monkeypatch.setattr("experiment_tools.simulate", lambda env, flag, metrics, n, effect, prefix: sent.append(n) or
                        {"control": {"visitors": n // 2, "conversions": 1}, "short": {"visitors": n // 2, "conversions": 2}})
    db = FakeDB()
    tools = ExperimentTools(db, fs=None)
    card = asyncio.run(tools.simulate_visitors("c1", {"visitors": 400, "rounds": 4}))
    assert sent == [100] and card["round"] == 1 and card["rounds"] == 4 and card["minutes_left"] >= 15
    assert asyncio.run(tools.send_due_rounds("c1")) is False  # not due yet
    db.exp["rounds"] = {**db.exp["rounds"], "next_at": 0}
    assert asyncio.run(tools.send_due_rounds("c1")) is True and sent == [100, 100]
    assert tools.rounds_state(db.exp)["sent"] == 2
