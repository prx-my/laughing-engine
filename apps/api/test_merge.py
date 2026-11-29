"""Seeded repos: anyone who connects GitHub gets push access, and merge puts a change on the real site
as them. Emojis never reach a person. GitHub is faked (run: uv run pytest)."""

import asyncio
import json

import httpx
import pytest
from cryptography.fernet import Fernet

import github
import present
import tools as tools_mod
from db import DB
from settings import Settings

ME, OWNER = "judge@example.com", "owner@example.com"
SEED = "owner/demo"


class FakeGitHub:
    """api.github.com for one repo: its owner, collaborators, invitations and pull requests."""

    def __init__(self):
        self.collaborators = {"owner"}
        self.invites: list[dict] = []
        self.pulls: list[dict] = []
        self.calls: list[tuple[str, str, str]] = []  # (whose token, method, path)
        self.not_mergeable_once = True

    def __call__(self, request: httpx.Request) -> httpx.Response:
        who = request.headers["authorization"].removeprefix("Bearer ")
        login = {"tok-owner": "owner", "tok-judge": "judge"}[who]
        path, method = request.url.path, request.method
        self.calls.append((login, method, path))
        body = json.loads(request.content) if request.content else {}
        if path == f"/repos/{SEED}":
            return httpx.Response(200, json={"full_name": SEED, "default_branch": "main", "homepage": "https://demo.example",
                                             "permissions": {"push": login in self.collaborators}})
        if path.startswith(f"/repos/{SEED}/collaborators/") and method == "PUT":
            if login != "owner":
                return httpx.Response(403)
            self.invites.append({"id": 7, "invitee": path.rsplit("/", 1)[1], "repository": {"full_name": SEED}})
            return httpx.Response(201, json={"id": 7})
        if path == "/user/repository_invitations":
            return httpx.Response(200, json=[i for i in self.invites if i["invitee"] == login])
        if path == "/user/repository_invitations/7" and method == "PATCH":
            self.collaborators.add(login)
            self.invites = [i for i in self.invites if i["invitee"] != login]
            return httpx.Response(204)
        if path == f"/repos/{SEED}/pulls" and method == "GET":
            return httpx.Response(200, json=self.pulls)
        if path == f"/repos/{SEED}/pulls" and method == "POST":
            if login not in self.collaborators:
                return httpx.Response(403)
            pr = {"number": 3, "state": "open", "merged_at": None, "html_url": f"https://github.com/{SEED}/pull/3",
                  "user": login, **body}
            self.pulls.append(pr)
            return httpx.Response(201, json=pr)
        if path == f"/repos/{SEED}/pulls/3/merge" and method == "PUT":
            if self.not_mergeable_once:  # GitHub hasn't worked out mergeability yet
                self.not_mergeable_once = False
                return httpx.Response(405, json={"message": "Pull Request is not mergeable"})
            self.pulls[0].update(state="closed", merged_at="now", merged_by=login)
            return httpx.Response(200, json={"merged": True})
        return httpx.Response(404)


@pytest.fixture
def env(tmp_path, monkeypatch):
    settings = Settings(
        public_urls=("http://localhost:3000",), google_client_id="g", google_client_secret="g",
        session_secret="s", allowed_emails=frozenset(), session_hours=1, github_client_id="c", github_client_secret="c",
        token_encryption_key=Fernet.generate_key().decode(), workspaces_dir=tmp_path / "ws", data_dir=tmp_path / "data",
    )
    db = DB(tmp_path / "app.db")
    fake = FakeGitHub()
    gh = github.GitHub(settings, db, http=httpx.AsyncClient(transport=httpx.MockTransport(fake)))
    for email, gid, login in ((OWNER, 1, "owner"), (ME, 2, "judge")):
        gh._store(email, {"access_token": f"tok-{login}", "expires_in": 28800}, gid, login)
    db.add_project("demo", "demo", f"https://github.com/{SEED}.git", str(tmp_path / "ws" / "demo"), "seed")
    db.add_chat(id="abcd1234", project="demo", user_email=ME, session_id="s", title="Shorter form",
                branch="le/abcd1234", directory=str(tmp_path / "chat"))
    db.update_chat("abcd1234", pushed_branch="le/abcd1234", status="published")

    async def git(cwd, *args, env=None, timeout=300):  # the chat's folder: everything already published
        return "0" if args[0] == "rev-list" else ""

    async def no_wait(_):
        return None

    monkeypatch.setattr(tools_mod.ws, "git", git)
    monkeypatch.setattr(tools_mod.asyncio, "sleep", no_wait)
    t = tools_mod.Tools(settings, db, gh, dev=None)
    return t, gh, db, fake


def test_connecting_github_joins_the_seeded_repo_as_yourself(env):
    _, gh, _, fake = env
    asyncio.run(gh.join_seeds(ME))
    assert "judge" in fake.collaborators
    assert ("owner", "PUT", f"/repos/{SEED}/collaborators/judge") in fake.calls  # invited by the owner
    assert ("judge", "PATCH", "/user/repository_invitations/7") in fake.calls  # accepted by the judge
    fake.calls.clear()
    assert asyncio.run(gh.join_seed(ME, SEED)) is True
    assert all(c[1] == "GET" for c in fake.calls)  # already in: no second invite


def test_merge_opens_and_merges_the_pr_as_the_chat_owner(env):
    t, _, db, fake = env
    out = asyncio.run(t.merge("abcd1234", {"message": "Shorter signup form"}))
    assert out == {"kind": "merged", "pr_url": f"https://github.com/{SEED}/pull/3", "site_url": "https://demo.example"}
    pr = fake.pulls[0]
    assert pr["user"] == "judge" and pr["merged_by"] == "judge" and pr["head"] == "le/abcd1234" and pr["base"] == "main"
    assert db.chat("abcd1234")["status"] == "merged"
    again = asyncio.run(t.merge("abcd1234", {"message": "x"}))  # pressing it twice changes nothing
    assert again["kind"] == "merged" and len(fake.pulls) == 1


def test_merge_needs_a_published_change(env):
    t, _, db, _ = env
    db.update_chat("abcd1234", pushed_branch=None)
    out = asyncio.run(t.merge("abcd1234", {"message": "x"}))
    assert out["plain"] and "Publish" in out["error"]


def test_merge_without_an_owner_connection_says_so_plainly(env):
    t, _, db, _ = env
    db.delete_github_account(OWNER)
    out = asyncio.run(t.merge("abcd1234", {"message": "x"}))
    assert out["plain"] and "access" in out["error"]


@pytest.mark.parametrize("raw, shown", [
    ("All set! 🚀", "All set!"),
    ("✅ Done. Your form is shorter 🎉🎉", "Done. Your form is shorter"),
    ("- 🔥 Faster\n- 👍🏽 Clearer\n- ✨", "- Faster\n- Clearer\n"),
    ("Team 👨‍👩‍👧 says hi ❤️", "Team says hi"),
    ("Press 1️⃣ then go", "Press 1 then go"),
    ("नमस्ते क्‍या हाल", "नमस्ते क्‍या हाल"),  # the joiner inside Hindi words stays
    ("Price → $5, © 2026", "Price → $5, © 2026"),  # arrows and signs aren't emojis
])
def test_no_emoji(raw, shown):
    assert present.no_emoji(raw) == shown


def test_no_emoji_in_a_streamed_piece_keeps_the_words_joined():
    assert present.no_emoji(" form 🚀", chunk=True) == " form"
