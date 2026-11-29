"""Flagsmith Admin API, as used by the agent's experiment tools.

The team's Flagsmith account holds one Flagsmith project (the free plan allows one). Each app
project gets its own *environment* in it: its own client key, flag values and experiments.
Flags are shared across environments, so flag names carry the app project's name.
Calls and body shapes are the ones proven by hand (docs/flagsmith.md).
"""

import random
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

API = "https://api.flagsmith.com/api/v1"


class FlagsmithError(Exception):
    pass


class Flagsmith:
    def __init__(self, api_key: str, project_id: int, http: httpx.AsyncClient | None = None):
        self.project_id = project_id
        self.http = http or httpx.AsyncClient(base_url=API, timeout=30, headers={"authorization": f"Api-Key {api_key}"})

    async def _call(self, method: str, path: str, **kw) -> dict | list | None:
        resp = await self.http.request(method, path, **kw)
        if resp.status_code >= 400:
            raise FlagsmithError(f"Flagsmith {method} {path} → {resp.status_code}: {resp.text[:300]}")
        return resp.json() if resp.content else None

    # environments (one per app project)
    async def environments(self) -> list[dict]:
        return (await self._call("GET", "/environments/", params={"project": self.project_id}))["results"]

    async def create_environment(self, name: str) -> dict:
        return await self._call("POST", "/environments/", json={"name": name, "project": self.project_id})

    # flags (project-wide) and their versions
    async def feature(self, name: str) -> dict | None:
        found = await self._call("GET", f"/projects/{self.project_id}/features/", params={"search": name, "page_size": 50})
        return next((f for f in found["results"] if f["name"] == name), None)

    async def create_feature(self, name: str, description: str) -> dict:
        return await self._call("POST", f"/projects/{self.project_id}/features/", json={
            "name": name, "type": "MULTIVARIATE", "initial_value": "control", "default_enabled": True, "description": description,
        })

    async def add_variation(self, feature_id: int, key: str) -> dict:
        # every variation needs a key, or Flagsmith records no exposures for it
        return await self._call("POST", f"/projects/{self.project_id}/features/{feature_id}/mv-options/", json={
            "feature": feature_id, "type": "unicode", "string_value": key, "default_percentage_allocation": 0, "key": key,
        })

    # metrics and experiments (per environment)
    async def metric_for(self, env_key: str, event: str, aggregation: str = "occurrence", direction: str = "up") -> int:
        """This environment's metric for an event counted one way (reused when it already exists)."""
        found = await self._call("GET", f"/environments/{env_key}/experiment-metrics/")
        for m in found["results"]:
            if (m.get("definition") or {}).get("event") == event and m.get("aggregation") == aggregation and m.get("direction", "up") == direction:
                return m["id"]
        made = await self._call("POST", f"/environments/{env_key}/experiment-metrics/", json={
            "name": f"{event.replace('_', ' ').capitalize()} ({aggregation})", "description": f"{aggregation} of {event}",
            "aggregation": aggregation, "direction": direction, "definition": {"version": 1, "event": event},
        })
        return made["id"]

    async def create_experiment(self, env_key: str, feature_id: int, variation_id: int, metrics: list[tuple[int, str]],
                                name: str, hypothesis: str, split: int = 50) -> dict:
        """metrics: (metric id, expected direction) — the goal first ("increase"/"decrease"), then any
        watch-outs ("not_decrease"/"not_increase"; Flagsmith refuses the hyphenated spellings)."""
        return await self._call("POST", f"/environments/{env_key}/experiments/", json={
            "feature": feature_id, "name": name[:250], "hypothesis": hypothesis,
            "metrics": [{"metric": m, "expected_direction": d} for m, d in metrics],
            "experiment_rollout": {
                "enabled": True, "rollout_percentage": 100,
                "feature_state_value": {"type": "string", "value": "control"},  # not "unicode": that body is refused
                "multivariate_feature_state_values": [{"multivariate_feature_option": variation_id, "percentage_allocation": split}],
            },
        })

    async def start(self, env_key: str, experiment_id: int) -> dict:
        return await self._call("POST", f"/environments/{env_key}/experiments/{experiment_id}/start/")

    async def results(self, env_key: str, experiment_id: int, refresh: bool) -> dict:
        if refresh:
            try:  # allowed once every 5 minutes; otherwise the last results stand
                await self._call("POST", f"/environments/{env_key}/experiments/{experiment_id}/results/refresh/")
            except FlagsmithError:
                pass
        return await self._call("GET", f"/environments/{env_key}/experiments/{experiment_id}/results/")

    async def refresh(self, env_key: str, experiment_id: int) -> bool:
        """Ask Flagsmith to recalculate the results (allowed once every 5 minutes)."""
        resp = await self.http.post(f"/environments/{env_key}/experiments/{experiment_id}/results/refresh/")
        # the enrollment-over-time graph on Flagsmith's dashboard is computed separately; keep it in step
        await self.http.post(f"/environments/{env_key}/experiments/{experiment_id}/exposures/refresh/")
        return resp.status_code < 400

    async def complete(self, env_key: str, experiment_id: int, variation_id: int | None) -> dict:
        body = {"rollout_decision": "variant", "rollout_variant": variation_id} if variation_id else {"rollout_decision": "control"}
        return await self._call("POST", f"/environments/{env_key}/experiments/{experiment_id}/complete/", json=body)


def simulate(env_key: str, flag: str, metrics: list[dict], visitors: int, effect: dict[str, float], prefix: str | None = None,
             on_visit=None) -> dict:
    """Send simulated visitors through a running experiment (the hackathon allows simulated traffic).

    Each visitor is a new identity and is served the flag (an exposure). Then, for every metric:
    occurrence → the event at most once; count → the event a few times; sum/mean → the event with
    a number (around the metric's typical value). `effect` scales the goal for each version
    ({"control": 0.10, "<new>": 0.13} = how often a visitor succeeds); watch-outs get the same
    chance in both versions, so only the goal should move."""
    from flagsmith import Flagsmith as SDK  # the SDK is only needed here

    sdk = SDK(environment_key=env_key, enable_events=True)
    prefix = prefix or f"sim-{uuid.uuid4().hex[:6]}"
    rng = random.Random()
    base = effect.get("control", 0.1)

    def visit(i: int) -> tuple[str | None, bool]:
        ident = f"{prefix}-{i:05d}"
        version = getattr(sdk.get_experiment_flag(flag, ident), "variant", None)
        if version is None:
            return None, False
        goal_hit = False
        for n, m in enumerate(metrics):
            chance = effect.get(version, base) if n == 0 else float(m.get("rate") or 0.3)
            if rng.random() >= chance:
                continue
            goal_hit = goal_hit or n == 0
            kind, typical = m.get("kind", "occurrence"), float(m.get("typical_value") or 1)
            lean = effect.get(version, base) / base if n == 0 and base else 1.0
            if kind == "count":
                for _ in range(1 + int(rng.random() * 3 * lean)):
                    sdk.track_event(m["event"], identifier=ident)
            elif kind in ("sum", "mean"):
                sdk.track_event(m["event"], identifier=ident, value=round(typical * lean * rng.uniform(0.6, 1.4), 2))
            else:
                sdk.track_event(m["event"], identifier=ident)
        return version, goal_hit

    seen: dict[str, list[int]] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for done, (version, converted) in enumerate(pool.map(visit, range(visitors)), 1):
            if on_visit:
                on_visit(done)  # how many of this round are in, for the live bar
            if version is not None:
                seen.setdefault(version, [0, 0])
                seen[version][0] += 1
                seen[version][1] += int(converted)
    sdk.close()  # flushes the buffered events
    return {v: {"visitors": n, "conversions": c} for v, (n, c) in seen.items()}
