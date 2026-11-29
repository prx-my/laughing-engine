"""Connect Vercel, a Vercel project per repo, and a branch's live link — with Vercel faked."""

import asyncio
import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

import auth
import vercel
from db import DB
from settings import Settings

ME = "me@example.com"


class FakeVercel:
    def __init__(self):
        self.projects = [{"id": "prj_old", "name": "existing", "link": {"type": "github", "org": "me", "repo": "linked"}}]
        self.patched: list[tuple[str, dict]] = []
        self.created: list[dict] = []
        self.team_params: list[str | None] = []
        self.deployments: list[dict] = []
        self.renewed = 0
        self.expired: set[str] = set()
        self.installation_gone = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, q = request.url.path, dict(request.url.params)
        if path == "/v2/oauth/access_token" and b"client_credentials" in request.content:
            form = parse_qs(request.content.decode())
            if form["installation_id"] != ["icfg_1"] or self.installation_gone:
                return httpx.Response(400, json={"error": "invalid_grant"})
            self.renewed += 1
            return httpx.Response(200, json={"access_token": f"vc-token-{self.renewed + 1}", "expires_in": 3600})
        if path == "/v2/oauth/access_token":
            form = parse_qs(request.content.decode())
            assert form["client_id"] == ["vc-client"] and form["code"] == ["the-code"]
            return httpx.Response(200, json={"access_token": "vc-token", "installation_id": "icfg_1", "user_id": "u1", "team_id": "team_1"})
        if request.headers["authorization"] in self.expired:
            return httpx.Response(401, json={"error": {"code": "forbidden", "message": "invalidToken"}})
        assert request.headers["authorization"].startswith("Bearer vc-token")
        self.team_params.append(q.get("teamId"))
        if path == "/v2/teams/team_1":
            return httpx.Response(200, json={"slug": "my-team"})
        if path == "/v10/projects":
            want = q["repoUrl"].removeprefix("https://github.com/")
            return httpx.Response(200, json={"projects": [p for p in self.projects if f"{p['link']['org']}/{p['link']['repo']}" == want]})
        if path == "/v11/projects" and request.method == "POST":
            body = json.loads(request.content)
            org, repo = body["gitRepository"]["repo"].split("/")
            made = {"id": f"prj_{len(self.projects)}", "name": body["name"], "link": {"type": "github", "org": org, "repo": repo}}
            self.projects.append(made)
            self.created.append(body)
            return httpx.Response(200, json=made)
        if path.startswith("/v9/projects/"):
            pid = path.rsplit("/", 1)[-1]
            if request.method == "PATCH":
                self.patched.append((pid, json.loads(request.content)))
                return httpx.Response(200, json={})
            return httpx.Response(200 if any(p["id"] == pid for p in self.projects) else 404, json={})
        if path == "/v6/deployments":
            return httpx.Response(200, json={"deployments": [d for d in self.deployments if d["meta"]["githubCommitRef"] == q["branch"]]})
        if path.startswith("/v13/deployments/"):
            return httpx.Response(200, json={"alias": ["app-git-le-abc-my-team.vercel.app", "app-xyz.vercel.app"]})
        return httpx.Response(404, json={"error": {"message": "no"}})


@pytest.fixture
def env(tmp_path):
    settings = Settings(
        public_urls=("http://localhost:3000",), google_client_id="g", google_client_secret="g",
        session_secret="test-secret", allowed_emails=frozenset({ME}), session_hours=1,
        vercel_client_id="vc-client", vercel_client_secret="vc-secret", vercel_integration_slug="twig-bot",
        token_encryption_key=Fernet.generate_key().decode(), workspaces_dir=tmp_path / "ws",
    )
    db = DB(tmp_path / "app.db")
    fake = FakeVercel()
    vc = vercel.Vercel(settings, db, http=httpx.AsyncClient(transport=httpx.MockTransport(fake)))
    app = FastAPI()
    app.include_router(vercel.build_router(settings, db, vc, auth.current_user_dependency(settings)))
    client = TestClient(app, follow_redirects=False)
    client.cookies.set(auth.SESSION_COOKIE, URLSafeTimedSerializer("test-secret").dumps({"email": ME}, salt="session"))
    return client, db, fake, vc


def connect(client):
    start = client.get("/auth/vercel")
    url = urlparse(start.headers["location"])
    assert url.netloc == "vercel.com" and url.path == "/integrations/twig-bot/new"
    state = parse_qs(url.query)["state"][0]
    return client.get("/auth/vercel/callback", params={"code": "the-code", "state": state, "configurationId": "icfg_1"})


def test_connect_stores_the_token_encrypted_and_links_existing_repos(env):
    client, db, fake, _ = env
    db.add_project("linked", "linked", "https://github.com/me/linked.git", "/x", ME, full_name="me/linked")
    db.add_project("fresh", "fresh", "https://github.com/me/fresh.git", "/y", ME, full_name="me/fresh")
    done = connect(client)
    assert done.headers["location"] == "http://localhost:3000/connect?vercel=connected"
    acct = db.vercel_account(ME)
    assert "vc-token" not in acct["access_token"] and acct["team_id"] == "team_1" and acct["account"] == "my-team"
    assert set(fake.team_params) == {"team_1"}  # every call is scoped to the team they picked
    # reuse the project already linked to the repo; create one for the other; previews made public
    assert db.get_state(ME, "linked", "vercel")["project_id"] == "prj_old"
    assert fake.created == [{"name": "fresh", "gitRepository": {"type": "github", "repo": "me/fresh"}}]
    assert {pid for pid, body in fake.patched if body["ssoProtection"] is None} == {"prj_old", "prj_1"}
    st = client.get("/api/vercel").json()
    assert st["connected"] and st["account"] == "my-team" and len(st["projects"]) == 2


def test_forged_state_is_refused(env):
    client, db, _, _ = env
    client.get("/auth/vercel")
    done = client.get("/auth/vercel/callback", params={"code": "the-code", "state": "forged"})
    assert done.headers["location"].endswith("vercel=expired")
    assert db.vercel_account(ME) is None


def test_branch_link_comes_from_vercel(env):
    client, db, fake, vc = env
    connect(client)
    db.add_project("app", "app", "https://github.com/me/app.git", "/z", ME, full_name="me/app")
    branch = "le/abc"
    url, state = asyncio.run(vc.branch_url(ME, "app", "me/app", branch))
    assert (url, state) == (None, "waiting")  # pushed, nothing built yet
    fake.deployments = [{"uid": "dpl_1", "url": "app-xyz.vercel.app", "state": "BUILDING", "meta": {"githubCommitRef": branch}}]
    assert asyncio.run(vc.branch_url(ME, "app", "me/app", branch)) == (None, "building")
    fake.deployments[0]["state"] = "READY"
    assert asyncio.run(vc.branch_url(ME, "app", "me/app", branch)) == ("https://app-git-le-abc-my-team.vercel.app", "ready")


def test_disconnect_forgets(env):
    client, db, _, _ = env
    db.add_project("linked", "linked", "https://github.com/me/linked.git", "/x", ME, full_name="me/linked")
    connect(client)
    client.post("/api/vercel/disconnect")
    assert db.vercel_account(ME) is None and db.get_state(ME, "linked", "vercel") is None
    assert client.get("/api/vercel").json()["connected"] is False


def test_a_seeded_repo_in_your_own_github_gets_linked_too(env):
    client, db, fake, _ = env
    db.save_github_account(ME, github_id=1, login="me", access_token="x")
    db.add_project("mine", "mine", "https://github.com/me/mine.git", "/a", "seed")       # seeded, your repo
    db.add_project("theirs", "theirs", "https://github.com/other/theirs.git", "/b", "seed")  # seeded, someone else's
    connect(client)
    assert db.get_state(ME, "mine", "vercel")["name"] == "mine"
    assert db.get_state(ME, "theirs", "vercel") is None
    assert [b["gitRepository"]["repo"] for b in fake.created] == ["me/mine"]


def test_short_lived_tokens_are_renewed(env):
    client, db, fake, vc = env
    connect(client)
    # the stored token's hour is up: the next call gets a fresh one first
    db.update_vercel_account(ME, access_expires_at="2000-01-01T00:00:00+00:00")
    assert asyncio.run(vc.account_name(ME)) == "my-team" and fake.renewed == 1
    # Vercel rejects a token early: one fresh try, then it works
    fake.expired.add("Bearer vc-token-2")
    assert asyncio.run(vc.account_name(ME)) == "my-team" and fake.renewed == 2
    # the integration was removed on Vercel: shows as not connected
    fake.expired.add("Bearer vc-token-3")
    fake.installation_gone = True
    with pytest.raises(vercel.NotConnected):
        asyncio.run(vc.account_name(ME))
