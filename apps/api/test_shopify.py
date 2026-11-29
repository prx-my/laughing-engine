"""Shopify: connect (OAuth + HMAC), expiring tokens, the theme as reference, tests through the app embed — Shopify faked."""

import asyncio
import base64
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
MAIN = "gid://shopify/OnlineStoreTheme/1"
INSTALL = "gid://shopify/AppInstallation/9"
EMBED_ON = json.dumps({"current": {"blocks": {"1": {"type": "shopify://apps/twigs/blocks/twigs/abc", "disabled": False}}}})


class FakeShopify:
    def __init__(self):
        self.issued = 0
        self.themes = {MAIN: {"layout/theme.liquid": "<html>{{ content_for_layout }}</html>",
                              "sections/hero.liquid": "<h1>Shop now</h1>", "assets/logo.png": None,
                              "config/settings_data.json": "/* auto-generated */\n" + EMBED_ON}}
        self.metafield: str | None = None
        self.theme_writes = 0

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
            if "currentAppInstallation" in q:
                return self.ok({"currentAppInstallation": {"id": INSTALL, "metafield": self.metafield and {"value": self.metafield}}})
            if "metafieldsSet" in q:
                m = v["m"][0]
                assert (m["ownerId"], m["namespace"], m["key"], m["type"]) == (INSTALL, "twigs", "config", "json")
                self.metafield = m["value"]
                return self.ok({"metafieldsSet": {"metafields": [{"id": "1"}], "userErrors": []}})
            if "files(first" in q:
                files = {n: c for n, c in self.themes[v["id"]].items() if not v.get("names") or n in v["names"]}
                nodes = [{"filename": n, "body": {"content": c} if c is not None else {"contentBase64": "iVBORw=="}}
                         for n, c in files.items()]
                return self.ok({"theme": {"files": {"nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None}}}})
            if "themeFiles" in q or "themeDuplicate" in q:
                self.theme_writes += 1  # Twigs must never write themes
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


def test_installing_from_shopify_while_signed_out_signs_in_first(env):
    client, *_ = env
    client.cookies.clear()
    resp = client.get("/auth/shopify", params={"shop": SHOP, "hmac": "x", "host": "y", "timestamp": "1"})
    assert resp.headers["location"] == "http://localhost:3000/auth/google?next=%2Fauth%2Fshopify%3Fshop%3Ddemo.myshopify.com"


def test_bad_store_address_is_refused(env):
    client, *_ = env
    assert client.get("/auth/shopify", params={"shop": "evil.com/x"}).status_code == 400


def chat_in(tmp_path, db, shop, client, chat_id="abc"):
    """A connected store's project and a chat branched from its base, with a test set up."""
    connect(client)
    client.post(f"/api/shopify/{SHOP}/password", json={"password": "letmein"})
    project = db.project(client.post(f"/api/shopify/{SHOP}/project").json()["slug"])
    asyncio.run(shop.sync_base(project, ME))
    folder = tmp_path / chat_id
    asyncio.run(ws.add_worktree(Path(project["directory"]), folder, f"le/{chat_id}", shopify.BASE_BRANCH))
    db.add_chat(id=chat_id, project=project["slug"], user_email=ME, directory=str(folder), branch=f"le/{chat_id}", session_id="s")
    db.save_experiment(chat_id, flag="demo__cta", feature_id=1, variant_key="new", variation_id=1, event="cta_click", metric_id=1)
    db.set_flagsmith_env(project["slug"], 1, "env-key")
    return project, {"id": chat_id, "user_email": ME, "directory": str(folder)}, folder


def test_tests_preview_then_publish_through_the_embed(env, tmp_path):
    client, db, shop, fake = env
    project, chat, folder = chat_in(tmp_path, db, shop, client)
    base = Path(project["directory"])
    assert (base / "sections/hero.liquid").read_text() == "<h1>Shop now</h1>"  # the theme, for reference

    (folder / "twigs/demo__cta").mkdir(parents=True)
    (folder / "twigs/demo__cta/new.css").write_text(".hero h1 { color: red }")
    (folder / "twigs/demo__cta/track.js").write_text("twigs.track('cta_click')")
    (folder / "twigs/demo__cta/notes.md").write_text("ignored")
    (folder / "sections/hero.liquid").write_text("<h1>Start free trial</h1>")  # theme edits never go up

    urls = asyncio.run(shop.preview_urls(chat, project, "/", "?variant=new"))
    assert urls["before"] == f"https://{SHOP}/?twigs_off=1" and urls["password"] == "letmein"
    token = parse_qs(urlparse(urls["after"]).query)["twigs_preview"][0]
    assert parse_qs(urlparse(urls["after"]).query)["variant"] == ["new"]

    feed = client.get(f"/api/shopify/preview/{token}", params={"shop": SHOP})  # what the embed fetches: no login, the token is the key
    assert client.get(f"/api/shopify/preview/{token}", params={"shop": "other.myshopify.com"}).status_code == 404  # not on another store
    assert feed.headers["access-control-allow-origin"] == "*"
    assert feed.json() == {"env": "env-key", "preview": {"flag": "demo__cta"},
                           "files": {"demo__cta/new.css": ".hero h1 { color: red }", "demo__cta/track.js": "twigs.track('cta_click')"}}
    assert client.get("/api/shopify/preview/forged").status_code == 404

    out = asyncio.run(shop.publish(chat, project, "Red headline"))
    assert out["kind"] == "live" and out["site"] == "shopify" and out["files"] == ["twigs/demo__cta/new.css", "twigs/demo__cta/track.js"]
    assert json.loads(fake.metafield) == {"env": "env-key", "files": feed.json()["files"]}
    assert fake.theme_writes == 0

    # a later chat starts from what's published, and publishing it keeps the other test
    asyncio.run(shop.sync_base(project, ME))
    assert (base / "twigs/demo__cta/new.css").read_text() == ".hero h1 { color: red }"
    asyncio.run(ws.add_worktree(base, tmp_path / "two", "le/two", shopify.BASE_BRANCH))
    (tmp_path / "two/twigs/demo__price").mkdir(parents=True)
    (tmp_path / "two/twigs/demo__price/new.js").write_text("document.title = 'x'")
    asyncio.run(shop.publish({"id": "two", "user_email": ME, "directory": str(tmp_path / "two")}, project, "Price"))
    assert sorted(json.loads(fake.metafield)["files"]) == ["demo__cta/new.css", "demo__cta/track.js", "demo__price/new.js"]


def test_preview_and_publish_wait_for_the_embed_to_be_switched_on(env, tmp_path):
    client, db, shop, fake = env
    project, chat, folder = chat_in(tmp_path, db, shop, client)
    fake.themes[MAIN]["config/settings_data.json"] = json.dumps({"current": {"blocks": {}}})
    (folder / "twigs/demo__cta").mkdir(parents=True)
    (folder / "twigs/demo__cta/new.css").write_text("h1 { color: red }")
    with pytest.raises(shopify.SiteError, match="activateAppId=client/twigs"):
        asyncio.run(shop.publish(chat, project, "x"))
    assert fake.metafield is None
    store = client.get("/api/shopify").json()["stores"][0]
    assert store["embed_on"] is False and store["turn_on_url"].startswith(f"https://{SHOP}/admin/themes/1/editor?")


def test_embed_on():
    on = {"type": "shopify://apps/twigs/blocks/twigs/abc", "disabled": False}
    assert shopify.embed_on(json.dumps({"current": {"blocks": {"x": on}}}).encode())
    assert not shopify.embed_on(json.dumps({"current": {"blocks": {"x": {**on, "disabled": True}}}}).encode())
    assert not shopify.embed_on(json.dumps({"current": {"blocks": {"x": {"type": "shopify://apps/other/blocks/reviews/1"}}}}).encode())
    assert not shopify.embed_on(json.dumps({"current": "Default"}).encode())  # old themes name a preset
    assert not shopify.embed_on(b"not json")


def webhook(client, topic, body, secret=SECRET):
    raw = json.dumps(body).encode()
    sig = base64.b64encode(hmac.new(secret.encode(), raw, hashlib.sha256).digest()).decode()
    return client.post("/api/shopify/webhooks", content=raw,
                       headers={"x-shopify-topic": topic, "x-shopify-hmac-sha256": sig, "content-type": "application/json"})


def test_compliance_webhooks(env, tmp_path):
    client, db, shop, _ = env
    project, chat, folder = chat_in(tmp_path, db, shop, client)
    assert webhook(client, "shop/redact", {"shop_domain": SHOP}, secret="wrong").status_code == 401
    assert db.shopify_store(ME, SHOP)
    assert webhook(client, "customers/redact", {"shop_domain": SHOP, "customer": {"id": 1}}).status_code == 200
    assert webhook(client, "shop/redact", {"shop_domain": SHOP}).status_code == 200
    assert db.shopify_store(ME, SHOP) is None
    assert not Path(project["directory"]).exists() and not folder.exists()


def test_valid_hmac():
    assert shopify.valid_hmac(signed({"shop": SHOP, "code": "c"}), SECRET)
    assert not shopify.valid_hmac({"shop": SHOP, "code": "c", "hmac": "00"}, SECRET)


def test_a_store_password_is_asked_for_only_when_the_store_has_one(env):
    client, db, shop, _ = env
    connect(client)
    assert asyncio.run(shop.needs_password(ME, SHOP)) is True  # its storefront redirects to /password
    client.post(f"/api/shopify/{SHOP}/password", json={"password": "letmein"})
    assert asyncio.run(shop.needs_password(ME, SHOP)) is False
