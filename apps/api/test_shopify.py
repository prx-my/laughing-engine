"""Shopify: connect (OAuth + HMAC), expiring tokens, the theme as a repo, preview and publish — with Shopify faked."""

import asyncio
import hashlib
import hmac
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

import auth
import shopify
import workspace as ws
from db import DB
from settings import Settings

ME = "me@example.com"
SHOP = "demo.myshopify.com"
SECRET = "shpss_secret"
MAIN, COPY = "gid://shopify/OnlineStoreTheme/1", "gid://shopify/OnlineStoreTheme/2"


class FakeShopify:
    def __init__(self):
        self.issued = 0
        self.themes = {MAIN: {"layout/theme.liquid": "<html>{{ content_for_layout }}</html>",
                              "sections/hero.liquid": "<h1>Shop now</h1>", "assets/logo.png": None}}
        self.writes: list[tuple[str, list[str]]] = []
        self.deletes: list[tuple[str, list[str]]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/":  # a development store's storefront
            return httpx.Response(302, headers={"location": f"https://{SHOP}/password"})
        if request.method == "GET" and request.url.path == "/password":
            return httpx.Response(200, text="<input type=password>")
        if request.url.path == "/admin/oauth/access_token":
            form = parse_qs(request.content.decode())
            if form.get("grant_type") == ["refresh_token"] and form["refresh_token"] != [f"refresh-{self.issued}"]:
                return httpx.Response(401, json={"error": "invalid_request"})
            self.issued += 1
            return httpx.Response(200, json={"access_token": f"shpat-{self.issued}", "expires_in": 3600, "scope": shopify.SCOPES,
                                             "refresh_token": f"refresh-{self.issued}", "refresh_token_expires_in": 7776000})
        if request.url.path.endswith("/graphql.json"):
            if not request.headers.get("x-shopify-access-token", "").startswith("shpat-"):
                return httpx.Response(401)
            body = json.loads(request.content)
            q, v = body["query"], body["variables"]
            if "roles: [MAIN]" in q:
                return self.ok({"themes": {"nodes": [{"id": MAIN}]}})
            if "themeDuplicate" in q:
                self.themes[COPY] = dict(self.themes[v["id"]])
                return self.ok({"themeDuplicate": {"newTheme": {"id": COPY}, "userErrors": []}})
            if "processing" in q:
                return self.ok({"theme": {"processing": False, "processingFailed": False}})
            if "files(first" in q:
                nodes = [{"filename": n, "body": {"content": c} if c is not None else {"contentBase64": "iVBORw=="}}
                         for n, c in self.themes[v["id"]].items()]
                return self.ok({"theme": {"files": {"nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None}}}})
            if "themeFilesUpsert" in q:
                self.writes.append((v["id"], [f["filename"] for f in v["files"]]))
                for f in v["files"]:
                    self.themes[v["id"]][f["filename"]] = f["body"]["value"]
                return self.ok({"themeFilesUpsert": {"job": {"id": "gid://shopify/Job/1"}, "userErrors": []}})
            if "job(id" in q:
                return self.ok({"job": {"done": True}})
            if "themeFilesDelete" in q:
                self.deletes.append((v["id"], v["files"]))
                return self.ok({"themeFilesDelete": {"deletedThemeFiles": [], "userErrors": []}})
        return httpx.Response(404)

    @staticmethod
    def ok(data):
        return httpx.Response(200, json={"data": data})


@pytest.fixture
def env(tmp_path):
    settings = Settings(
        public_urls=("http://localhost:3000",), google_client_id="g", google_client_secret="g",
        session_secret="test-secret", allowed_emails=frozenset(), session_hours=1,
        shopify_client_id="client", shopify_client_secret=SECRET,
        token_encryption_key=Fernet.generate_key().decode(), workspaces_dir=tmp_path / "ws",
    )
    db = DB(tmp_path / "app.db")
    fake = FakeShopify()
    shop = shopify.Shopify(settings, db, http=httpx.AsyncClient(transport=httpx.MockTransport(fake)))
    app = FastAPI()
    app.include_router(shopify.build_router(settings, db, shop, auth.current_user_dependency(settings)))
    client = TestClient(app, follow_redirects=False)
    client.cookies.set(auth.SESSION_COOKIE, URLSafeTimedSerializer("test-secret").dumps({"email": ME}, salt="session"))
    return client, db, shop, fake


def signed(params: dict) -> dict:
    msg = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    return {**params, "hmac": hmac.new(SECRET.encode(), msg.encode(), hashlib.sha256).hexdigest()}


def connect(client, tamper=False):
    start = client.get("/auth/shopify", params={"shop": "demo"})  # the bare name is completed
    url = urlparse(start.headers["location"])
    assert url.netloc == SHOP and url.path == "/admin/oauth/authorize"
    q = parse_qs(url.query)
    assert q["scope"] == [shopify.SCOPES] and q["redirect_uri"] == ["http://localhost:3000/auth/shopify/callback"]
    params = signed({"code": "c", "shop": SHOP, "state": q["state"][0], "timestamp": "1"})
    if tamper:
        params["code"] = "other"
    return client.get("/auth/shopify/callback", params=params)


def test_connect_stores_encrypted_expiring_tokens(env):
    client, db, _, _ = env
    assert connect(client).headers["location"] == "http://localhost:3000/home/demo"  # one step: straight into the store's project
    assert shopify.is_shopify(db.project("demo"))
    store = db.shopify_store(ME, SHOP)
    assert "shpat-1" not in store["access_token"] and store["refresh_expires_at"]
    assert client.get("/api/shopify").json()["stores"][0]["shop"] == SHOP


def test_a_forged_callback_is_refused(env):
    client, db, _, _ = env
    assert connect(client, tamper=True).headers["location"].endswith("/connect?shopify=denied")
    assert db.shopify_store(ME, SHOP) is None


def test_expired_token_is_refreshed_and_both_tokens_replaced(env):
    client, db, shop, fake = env
    connect(client)
    db.update_shopify_store(ME, SHOP, access_expires_at="2000-01-01T00:00:00+00:00")
    assert asyncio.run(shop.token(ME, SHOP)) == "shpat-2"
    assert shop._open(db.shopify_store(ME, SHOP)["refresh_token"]) == "refresh-2"


def test_bad_store_address_is_refused(env):
    client, *_ = env
    assert client.get("/auth/shopify", params={"shop": "evil.com/x"}).status_code == 400


def test_theme_as_a_repo_preview_then_publish(env, tmp_path):
    client, db, shop, fake = env
    connect(client)
    client.post(f"/api/shopify/{SHOP}/password", json={"password": "letmein"})
    assert shop.storefront_password(ME, SHOP) == "letmein"
    slug = client.post(f"/api/shopify/{SHOP}/project").json()["slug"]
    project = db.project(slug)
    assert shopify.is_shopify(project) and slug == "demo"

    # base folder = git copy of the live theme; the chat branches from it like a GitHub chat
    asyncio.run(shop.sync_base(project, ME))
    base, folder = Path(project["directory"]), tmp_path / "chat"
    assert (base / "sections/hero.liquid").read_text() == "<h1>Shop now</h1>"
    asyncio.run(ws.add_worktree(base, folder, "le/abc", shopify.BASE_BRANCH))
    (folder / "sections/hero.liquid").write_text("<h1>Start free trial</h1>")
    (folder / "notes.txt").write_text("not a theme file")  # never uploaded
    chat = {"id": "abc", "user_email": ME, "directory": str(folder)}

    assert asyncio.run(shop.preview(chat, project)) == "2"  # a private copy of the live theme
    assert fake.writes == [(COPY, ["sections/hero.liquid"])]
    assert fake.themes[MAIN]["sections/hero.liquid"] == "<h1>Shop now</h1>"  # the live store is untouched

    out = asyncio.run(shop.publish(chat, project, "Start free trial button"))
    assert out == {"kind": "live", "live_url": f"https://{SHOP}/", "state": "ready", "files": ["sections/hero.liquid"]}
    assert fake.themes[MAIN]["sections/hero.liquid"] == "<h1>Start free trial</h1>"


def test_valid_hmac():
    assert shopify.valid_hmac(signed({"shop": SHOP, "code": "c"}), SECRET)
    assert not shopify.valid_hmac({"shop": SHOP, "code": "c", "hmac": "00"}, SECRET)


def test_a_store_password_is_asked_for_only_when_the_store_has_one(env):
    client, db, shop, _ = env
    connect(client)
    assert asyncio.run(shop.needs_password(ME, SHOP)) is True  # its storefront redirects to /password
    client.post(f"/api/shopify/{SHOP}/password", json={"password": "letmein"})
    assert asyncio.run(shop.needs_password(ME, SHOP)) is False
