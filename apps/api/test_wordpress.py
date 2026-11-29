"""WordPress: connect through the plugin's one-time token, private-address guard, the plugin zip — WordPress faked.
(The full theme → preview copy → publish path was also run against a real WordPress in Docker.)"""

import zipfile
from io import BytesIO

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

import auth
import wordpress
from db import DB
from settings import Settings

ME = "me@example.com"
SITE = "https://bloom.example/"


class FakeSite:
    def __init__(self):
        self.token_used = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        route = request.url.params.get("rest_route")
        if route == "/twigs/v1/connect":
            if self.token_used or b'"tok"' not in request.content:
                return httpx.Response(403, json={"code": "twigs_bad_token", "message": "expired"})
            self.token_used = True
            return httpx.Response(200, json={"key": "site-key", "site": SITE, "name": "Bloom Shop", "theme": "twentytwentyfive"})
        return httpx.Response(404, json={"message": "no route"})


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("WORDPRESS_ALLOW_PRIVATE", "1")  # the fake site's name doesn't resolve
    settings = Settings(public_urls=("http://localhost:3000",), google_client_id="g", google_client_secret="g",
                        session_secret="test-secret", allowed_emails=frozenset(), session_hours=1,
                        token_encryption_key=Fernet.generate_key().decode(), workspaces_dir=tmp_path / "ws")
    db = DB(tmp_path / "app.db")
    wp = wordpress.WordPress(settings, db, http=httpx.AsyncClient(transport=httpx.MockTransport(FakeSite())))
    app = FastAPI()
    app.include_router(wordpress.build_router(settings, db, wp, auth.current_user_dependency(settings)))
    client = TestClient(app, follow_redirects=False)
    return client, db


def sign_in(client):
    client.cookies.set(auth.SESSION_COOKIE, URLSafeTimedSerializer("test-secret").dumps({"email": ME}, salt="session"))


def test_connect_lands_in_the_sites_project_and_keeps_the_key_encrypted(env):
    client, db = env
    sign_in(client)
    resp = client.get("/auth/wordpress", params={"site": "https://Bloom.example", "token": "tok"})
    assert resp.headers["location"] == "http://localhost:3000/home/bloom-example"
    row = db.wordpress_site(ME, SITE)
    assert row and "site-key" not in row["site_key"]
    assert db.project("bloom-example")["repo_url"] == f"wordpress:{SITE}"
    # the plugin's token is single use
    assert client.get("/auth/wordpress", params={"site": SITE, "token": "tok"}).headers["location"].endswith("wordpress=expired")


def test_signed_out_visitors_sign_in_first_then_come_back(env):
    client, _ = env
    resp = client.get("/auth/wordpress", params={"site": SITE, "token": "tok"})
    assert resp.headers["location"].startswith("http://localhost:3000/auth/google?next=%2Fauth%2Fwordpress%3F")


def test_private_addresses_are_refused(env, monkeypatch):
    client, db = env
    monkeypatch.delenv("WORDPRESS_ALLOW_PRIVATE")
    sign_in(client)
    for site in ("http://127.0.0.1:8080", "http://localhost/", "http://10.0.0.5/"):
        assert client.get("/auth/wordpress", params={"site": site, "token": "tok"}).headers["location"].endswith("wordpress=failed")
    assert db.wordpress_sites(ME) == []


def test_site_addresses_are_normalized():
    assert wordpress.normalize("https://Example.com") == "https://example.com/"
    assert wordpress.normalize("https://example.com/blog") == "https://example.com/blog/"
    for bad in ("ftp://example.com", "https://user:pw@example.com", "example.com"):
        with pytest.raises(wordpress.SiteError):
            wordpress.normalize(bad)


def test_the_plugin_downloads_as_an_installable_zip(env):
    client, _ = env
    resp = client.get("/api/wordpress/plugin.zip")
    assert resp.status_code == 200 and resp.headers["content-type"] == "application/zip"
    assert "twigs/twigs.php" in zipfile.ZipFile(BytesIO(resp.content)).namelist()


def test_sign_in_only_returns_to_same_site_paths():
    assert auth.SAFE_NEXT.match("/auth/wordpress?site=https%3A%2F%2Fx.com%2F&token=t")
    for bad in ("//evil.com", "https://evil.com", "/\\evil.com", "evil.com"):
        assert not auth.SAFE_NEXT.match(bad)
