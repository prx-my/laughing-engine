"""Flagsmith's own dashboard behind our read-only gate: reading works, changing and secrets don't."""
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

import flagsmith_dashboard


def client():
    seen = []

    def flagsmith(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"next": "https://api.flagsmith.com/api/v1/projects/?page=2", "results": [1]})

    http = httpx.AsyncClient(base_url=flagsmith_dashboard.FLAGSMITH, transport=httpx.MockTransport(flagsmith))
    app = FastAPI()
    app.include_router(flagsmith_dashboard.build_router("team-key", http))
    return TestClient(app), seen


def test_reading_goes_to_flagsmith_with_the_team_key_added_on_the_server():
    c, seen = client()
    r = c.get("/api/v1/projects/?organisation=1", headers={"authorization": "Token from-the-browser"})
    assert r.status_code == 200 and r.json()["next"] == "/api/v1/projects/?page=2"  # paging stays on the gate
    assert seen[0].headers["authorization"] == "Api-Key team-key" and seen[0].url.params["organisation"] == "1"


def test_nothing_can_be_changed():
    c, seen = client()
    for method in ("post", "put", "patch", "delete"):
        assert getattr(c, method)("/api/v1/environments/k/experiments/7/complete/").status_code == 403
    assert c.post("/api/v1/environments/k/experiments/").status_code == 403
    assert not seen


def test_recalculating_a_tests_numbers_is_allowed():
    c, seen = client()
    assert c.post("/api/v1/environments/k/experiments/7/results/refresh/").status_code == 200
    assert c.post("/api/v1/environments/k/experiments/7/exposures/refresh/").status_code == 200
    assert [r.method for r in seen] == ["POST", "POST"]


def test_secrets_and_people_are_empty_and_the_viewer_is_not_a_real_person():
    c, seen = client()
    assert c.get("/api/v1/environments/k/api-keys/").json() == []
    assert c.get("/api/v1/organisations/1/users/").json() == []
    assert c.get("/api/v1/organisations/1/groups/").json()["results"] == []
    assert c.get("/api/v1/auth/users/me/").json()["email"] == "viewer@twig"
    assert c.get("/api/v1/projects/1/my-permissions/").json()["admin"] is True
    assert not seen


def test_secrets_stay_hidden_when_the_path_is_encoded_twice():
    c, seen = client()
    # paths as sent on the wire: uvicorn decodes once ("api%2Dkeys"), and Flagsmith would decode again
    for path in ("environments/k/api%252Dkeys/", "organisations/1/u%2573ers/", "organisations/1/usage%252Ddata/",
                 "projects/1/..%252F..%252Fusers/", "projects/1/%2E%2E/users/",  # ".." alone, with no "%" left
                 "environments/k/api-keys%3F/", "environments/k/api-keys%23", "environments/k/api-keys%3Bx/"):
        # TestClient decodes twice (httpx, then Starlette), so add the layer it takes off
        assert c.get(f"/api/v1/{path.replace('%', '%25')}").status_code == 404
    assert not seen


def test_a_chat_links_to_its_experiment():
    assert flagsmith_dashboard.experiment_url(5, "key", 7) == "/project/5/environment/key/experiments/7"
    assert flagsmith_dashboard.experiment_url(5, "key", None) == "/project/5/environment/key/experiments"


def test_a_format_suffix_does_not_reach_a_secret():
    c, seen = client()
    assert c.get("/api/v1/environments/k/api-keys.json").json() == []
    assert not seen
