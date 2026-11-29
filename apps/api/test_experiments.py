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
         "inference": {"short": {"lift": -0.25, "ci_low": watch_low, "ci_high": watch_high, "chance_to_win": 0.02 if watch_high < 0 else 0.3}}},  # "more" metric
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

    others: list = []

    def running_experiments(self, project, but_not=""):
        return list(self.others)


def test_visitors_arrive_in_rounds(monkeypatch):
    sent = []
    monkeypatch.setattr("experiment_tools.simulate", lambda env, flag, metrics, n, effect, prefix, on_visit=None: sent.append(n) or
                        {"control": {"visitors": n // 2, "conversions": 1}, "short": {"visitors": n // 2, "conversions": 2}})
    db = FakeDB()
    tools = ExperimentTools(db, fs=None)
    card = asyncio.run(tools.simulate_visitors("c1", {"visitors": 400, "rounds": 4}))
    assert sent == [100] and card["round"] == 1 and card["rounds"] == 4 and card["minutes_left"] >= 15
    assert asyncio.run(tools.send_due_rounds("c1")) is False  # not due yet
    db.exp["rounds"] = {**db.exp["rounds"], "next_at": 0}
    assert asyncio.run(tools.send_due_rounds("c1")) is True and sent == [100, 100]
    assert tools.rounds_state(db.exp)["sent"] == 2


# ---------------------------------------------------------------- grounded results Q&A

from experiment_tools import fact_sheet, state_of  # noqa: E402
from chat import to_message  # noqa: E402


def test_too_early_follows_flagsmith_exactly():
    # Flagsmith: 50+ visitors per version, and 5+ conversions for yes/no metrics; nothing stricter of ours
    assert state_of("occurrence", "more", {"n": 49, "sum": 9}, {"n": 300, "sum": 30}, 0.99) == "too early"
    assert state_of("occurrence", "more", {"n": 60, "sum": 4}, {"n": 60, "sum": 9}, 0.99) == "too early"
    assert state_of("occurrence", "more", {"n": 50, "sum": 5}, {"n": 50, "sum": 9}, 0.95) == "clearly better"
    assert state_of("sum", "more", {"n": 50, "sum": 0}, {"n": 50, "sum": 0}, 0.04) == "clearly worse"  # no conversion bar for amounts
    # Flagsmith's chance already follows the direction: a "less is better" metric with fewer events has a HIGH chance
    assert state_of("count", "less", {"n": 50, "sum": 9}, {"n": 50, "sum": 3}, 0.98) == "clearly better"
    assert state_of("occurrence", "less", {"n": 113, "sum": 13}, {"n": 87, "sum": 13}, 0.265) == "no clear difference yet"


def test_clear_comes_from_flagsmith_chance_not_from_the_range():
    # the live case: 95.3% chance (Flagsmith says winning) while the 95% range still just crosses zero
    assert state_of("occurrence", "more", {"n": 205, "sum": 13}, {"n": 195, "sum": 27}, 0.953) == "clearly better"
    assert state_of("occurrence", "more", {"n": 205, "sum": 13}, {"n": 195, "sum": 27}, 0.80) == "no clear difference yet"


def test_no_clear_difference_is_not_too_early_and_keeps_its_numbers():
    s = summarize(two_metrics(-0.4, 0.2), "short", METRICS)
    sheet = fact_sheet(s, "running")
    watch = sheet["metrics"][1]
    assert watch["state"] == "no clear difference yet"
    assert watch["change"] == "-25%" and watch["likely_range"] == ["-40%", "+20%"]
    assert sheet["metrics"][0]["state"] == "clearly better" and sheet["metrics"][0]["current_version"] == "10.0%"
    assert any("device" in c for c in sheet["cannot_tell"])


def test_the_fact_sheet_is_for_the_agent_only():
    s = summarize(two_metrics(-0.4, 0.2), "short", METRICS)
    card = present.card("results", "completed", {**s, "facts": fact_sheet(s, "running")})
    assert "facts" not in card and "cannot_tell" not in json.dumps(card)


def _turn(text: str, results: dict):
    return [{"who": "you", "text": "how much did signups go up?"},
            {"who": "bot", "text": "", "cards": [present.card("results", "completed", results)]},
            {"who": "bot", "text": text, "cards": []}]


def test_numbers_in_a_results_reply_are_checked_against_the_results():
    s = summarize(two_metrics(-0.4, 0.2), "short", METRICS)
    good = _turn("Signups went from 10% to 20%, up 100% (likely +40% to +160%), a 99% chance the new version is better.", s)
    present.check_numbers(good)
    assert "check" not in good[-1]
    bad = _turn("Signups went up 37%, and about 1,500 more people joined.", s)
    present.check_numbers(bad)
    assert bad[-1]["check"] == present.NUMBERS_CHECK


def test_replies_without_results_are_not_checked():
    turn = [{"who": "you", "text": "remove two fields"}, {"who": "bot", "text": "I removed 2 fields, so the form has 40% fewer now.", "cards": []}]
    present.check_numbers(turn)
    assert "check" not in turn[-1]


def test_explain_results_draws_a_results_card():
    m = to_message({"id": "m1", "type": "assistant", "content": [
        {"type": "tool", "name": "laughing-engine_explain_results", "state": {"status": "completed", "content": [
            {"type": "text", "text": json.dumps({"badge": "winner", "facts": {"cannot_tell": ["x"]}})}]}}]})
    assert m["cards"] == [{"kind": "results", "status": "completed", "badge": "winner"}]


def test_counts_and_percent_forms_are_not_flagged_but_a_made_up_percent_is():
    s = summarize(two_metrics(-0.4, 0.2), "short", METRICS)
    ok = _turn("Both versions ran (2 versions, 600 visitors). Signups are at 10.0% vs 20.0%, about 20% for the new one, "
               "+100% overall; a 0.99 chance.", s)
    present.check_numbers(ok)
    assert "check" not in ok[-1]
    made_up = _turn("Signups rose 37% for the new version.", s)
    present.check_numbers(made_up)
    assert made_up[-1]["check"]


# ---------------------------------------------------------------- estimates: time to clear, money

from experiment_tools import money, outlook  # noqa: E402


def _hist(*points):
    return [{"at": at, "visitors_now": n // 2, "visitors_new": n - n // 2, "metrics": []} for at, n in points]


def test_time_to_clear_is_estimated_from_flagsmith_chance_and_the_pace():
    s = summarize(payload(200, 16, 200, 30, 0.87), "short")  # leaning: 87%
    two = _hist(("2026-11-29T10:00:00Z", 200), ("2026-11-29T10:10:00Z", 400))  # 20 visitors a minute
    o = outlook(s, two)
    assert o["towards"] == "new" and o["visitors"] > 0 and o["minutes"] == round(o["visitors"] / 20)
    assert o["text"].startswith("About") and "if the difference holds" in o["text"]
    assert outlook(summarize(payload(300, 30, 300, 60, 0.99), "short"), two) is None  # already clear
    assert "visitors" in outlook(s, two[:1])["text"]  # one snapshot: no pace, still a visitor estimate
    assert outlook(summarize(payload(200, 20, 200, 20, 0.52), "short"), two)["text"].startswith("Too close")


def test_money_only_for_totals_with_a_currency():
    m = {"kind": "sum", "unit": "$", "now": {"per_visitor": 4.0}, "new": {"per_visitor": 4.5}}
    two = _hist(("2026-11-29T10:00:00Z", 200), ("2026-11-29T10:10:00Z", 400))
    out = money(m, two)
    assert out["per_1000"] == 500 and out["per_month"] == round(0.5 * 20 * 60 * 24 * 30)
    assert out["text"].startswith("$500 per 1,000 visitors")
    assert money({**m, "unit": None}, two) is None and money({**m, "kind": "occurrence"}, two) is None
    assert money({**m, "reading": "too early"}, two) is None  # not from too little data
    sim = money(m, two, real_traffic=False)  # simulated visitors: no per-month figure
    assert "per_month" not in sim and sim["text"] == "$500 per 1,000 visitors, if the difference holds"


# ---------------------------------------------------------------- the report

import report  # noqa: E402


def test_the_report_shows_what_the_cards_show_and_no_keys():
    s = summarize(two_metrics(-0.4, 0.2), "short", METRICS)
    shown = present.experiment({"event": "signup_completed", "status": "running", "updated_at": "now", "flag": "secret_flag",
                                "results": s, "metrics": METRICS, "history": [snapshot(s), {**snapshot(s), "at": "2026-11-29T10:10:00Z"}]})
    page = report.build_html("Shorter form", "signup-demo", shown)
    assert "secret_flag" not in page and "signup_completed" not in page and "metric_id" not in page
    assert "Signups (main goal)" in page and "Money spent" in page and "+100%" in page and "Clearly better" in page
    assert "<svg" in page and "can't tell" in page


def test_send_report_gives_a_download_card():
    db = FakeDB()
    db.chat = lambda _: {"id": "c1", "title": "Shorter form", "project": "p", "directory": "."}
    card = asyncio.run(ExperimentTools(db, fs=None).send_report("c1", {}))
    assert card == {"kind": "report", "url": "/api/chats/c1/report.pdf", "title": "Shorter form: results"}
    assert present.card("report", "completed", {**card, "extra": "x"}) == {"kind": "report", "status": "completed", **{k: card[k] for k in ("url", "title")}}


# ---------------------------------------------------------------- robustness

class FakeFlagsmith:
    def __init__(self, fail_start_once=True):
        self.created, self.started, self.fail = [], [], fail_start_once

    async def create_experiment(self, env, feature, variation, metrics, name, hypothesis):
        self.created.append(metrics)
        return {"id": 100 + len(self.created)}

    async def start(self, env, eid):
        if self.fail:
            self.fail = False
            raise RuntimeError("cut off")
        self.started.append(eid)


def test_starting_a_test_is_safe_to_retry():
    db = FakeDB()
    db.exp.update(status="ready", experiment_id=None, feature_id=1, variation_id=2,
                  metrics=[{"event": "e", "kind": "occurrence", "better": "more", "role": "goal", "label": "E", "metric_id": 5}])
    fs = FakeFlagsmith()
    tools = ExperimentTools(db, fs)
    with pytest.raises(RuntimeError):
        asyncio.run(tools.start_experiment("c1", {}))
    assert db.exp["experiment_id"] == 101 and db.exp["status"] == "ready"
    asyncio.run(tools.start_experiment("c1", {}))  # the retry starts the same experiment
    assert len(fs.created) == 1 and fs.started == [101] and db.exp["status"] == "running"


def test_a_second_test_on_the_site_waits_for_the_persons_say_so():
    db = FakeDB()
    db.exp.update(status="ready", experiment_id=None, feature_id=1, variation_id=2,
                  metrics=[{"event": "e", "kind": "occurrence", "better": "more", "role": "goal", "label": "E", "metric_id": 5}])
    db.others = [{"chat_id": "c0", "flag": "p__sale", "title": "make the main button say Shop the sale"}]
    fs = FakeFlagsmith(fail_start_once=False)
    tools = ExperimentTools(db, fs)
    out = asyncio.run(tools.start_experiment("c1", {}))
    assert out["plain"] and "Shop the sale" in out["error"] and out["already_running"][0]["flag"] == "p__sale"
    assert fs.created == [] and db.exp["status"] == "ready"  # nothing started
    asyncio.run(tools.start_experiment("c1", {"also_running_ok": True}))  # they said run both
    assert db.exp["status"] == "running"


def test_running_experiments_lists_other_chats_running_tests(tmp_path):
    from db import DB
    d = DB(tmp_path / "app.db")
    d.add_project("p", "P", "shopify://x.myshopify.com", str(tmp_path / "p"), "me")
    for cid, status in (("a", "running"), ("b", "running"), ("c", "shipped")):
        d.add_chat(id=cid, project="p", user_email="me", session_id=cid, title=f"chat {cid}", branch=cid, directory=str(tmp_path / cid))
        d.save_experiment(cid, flag=f"p__{cid}", feature_id=1, variant_key="new", variation_id=1, event="e", metric_id=1, status=status)
    assert [(o["chat_id"], o["title"]) for o in d.running_experiments("p", but_not="b")] == [("a", "chat a")]


def test_dev_servers_are_capped_and_the_least_recent_stops(tmp_path, monkeypatch):
    import workspace as ws
    dev = ws.DevServers(tmp_path, limit=2)
    stopped = []
    monkeypatch.setattr(dev, "stop", lambda d: (stopped.append(str(d)), dev.running.pop(str(d), None)))
    class P:
        def poll(self):
            return None
    dev.running = {"a": (P(), 1), "b": (P(), 2)}
    import time as _t
    now = _t.monotonic()
    dev.used = {"a": now - 60, "b": now - 30}
    dev._make_room("c")
    assert stopped == ["a"]  # least recently used goes first; room for the new one
    dev.running = {"b": (P(), 2)}
    dev.used = {"b": now - 3600}  # idle for an hour
    dev._make_room("c")
    assert stopped == ["a", "b"]
