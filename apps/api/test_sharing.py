"""Shareable links: anyone can read a project, its chats and its results; only a chat's owner can write."""
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

import chat as chat_module
from db import DB


def current_user(request: Request) -> dict:
    email = request.headers.get("x-user")
    if not email:
        raise HTTPException(401, "not signed in")
    return {"email": email}


class Oc:
    async def session(self, _):
        return {"title": "Shorter form"}

    async def messages(self, _):
        return []

    async def permission_requests(self, _):
        return []

    async def forms(self, _):
        return []


class Tools:
    def build_status(self, _):
        return None


def client(tmp_path):
    db = DB(tmp_path / "app.db")
    db.add_project("demo", "Demo", "https://github.com/a/demo.git", str(tmp_path / "demo"), "owner@x.com")
    db.add_chat(id="abcd1234", project="demo", user_email="owner@x.com", session_id="s", branch="b", directory=str(tmp_path))
    app = FastAPI()
    app.include_router(chat_module.build_router(None, db, Oc(), Tools(), current_user, chats=None))
    return TestClient(app)


def test_a_visitor_reads_the_project_chat_and_results_without_signing_in(tmp_path):
    c = client(tmp_path)
    p = c.get("/api/projects/demo").json()
    assert p["can_write"] is False and p["signed_in"] is False and [x["id"] for x in p["chats"]] == ["abcd1234"]
    shown = c.get("/api/chats/abcd1234").json()
    assert shown["chat"]["can_write"] is False and shown["chat"]["owner"] is None  # no email for visitors
    assert c.get("/api/projects/demo/results").status_code == 200


def test_only_the_owner_can_write(tmp_path):
    c = client(tmp_path)
    assert c.get("/api/projects/demo", headers={"x-user": "owner@x.com"}).json()["can_write"] is True
    assert c.get("/api/chats/abcd1234", headers={"x-user": "owner@x.com"}).json()["chat"]["can_write"] is True
    assert c.post("/api/chats/abcd1234/messages", json={"text": "hi"}).status_code == 401
    assert c.post("/api/chats/abcd1234/messages", json={"text": "hi"}, headers={"x-user": "other@x.com"}).status_code == 403
    assert c.get("/api/projects/nope").status_code == 404


def test_a_chat_dashboard_is_public_and_empty_before_a_test(tmp_path):
    c = client(tmp_path)
    d = c.get("/api/chats/abcd1234/dashboard").json()
    assert d["project"] == {"slug": "demo", "title": "Demo"} and d["test"] is None
    assert c.get("/api/chats/ffffffff/dashboard").status_code == 404
