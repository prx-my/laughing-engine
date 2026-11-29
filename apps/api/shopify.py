"""Connect Shopify stores and run A/B tests through the Twigs app embed — no theme writes.

- Connect: OAuth authorization code grant with expiring offline tokens (1 h access token,
  90-day refresh token, both replaced on every refresh), stored encrypted like GitHub's.
  Scope read_themes only: writing theme files from a public app needs an exemption Shopify
  rarely grants, so Twigs never writes them.
- A connected store becomes a project whose repo_url is "shopify://<shop>". Its base folder is
  a git copy of the live theme (read-only, so the agent knows the markup) plus the published
  test files under twigs/, on branch "live"; each chat gets a worktree branch from it.
- The agent writes twigs/<flag>/<variant>.css|.js and twigs/<flag>/track.js. The app embed
  (apps/shopify-app) loads Flagsmith in the storefront, picks each visitor's version and runs them.
- Preview: ?twigs_preview=<signed chat id> makes the embed fetch that chat's files from Twigs.
- Publish: the chat's files go into an app-owned metafield (twigs.config) the embed reads.

Admin GraphQL only (REST is legacy and not allowed for new public apps).
"""

import asyncio
import base64
import hashlib
import hmac
import json
import re
import secrets
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field

import sites
from db import DB
from sites import BASE_BRANCH, NotConnected, SiteError  # noqa: F401 (BASE_BRANCH re-exported)
from settings import Settings

API_VERSION = "2026-10"
SCOPES = "read_themes"
SHOP = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]*\.myshopify\.com$")
STATE_COOKIE = "le_shopify_state"
STATE_MAX_AGE = 600
EMBED = "twigs"                  # the app embed block's handle: apps/shopify-app/extensions/twigs-embed/blocks/twigs.liquid
TWIGS_DIR = "twigs"              # where the agent writes test files in a chat
TEST_FILE = re.compile(r"^[a-z0-9_]{1,60}/[a-z0-9_]{1,60}\.(css|js)$")  # <flag>/<variant or track>.css|js
METAFIELD_NS, METAFIELD_KEY = "twigs", "config"
# shortcut: one JSON metafield holds every published test; ~60 KB is a safe cap. If stores outgrow it,
# serve big tests from Twigs and keep only an index in the metafield.
MAX_CONFIG = 60_000
PREVIEW_MAX_AGE = 30 * 24 * 3600
NOTES = """\
This project is a Shopify store. Its live theme is here (layout/, sections/, snippets/, templates/,
assets/, config/, locales/) for reference only: Twigs never uploads theme files, so editing them
does nothing. Read them to learn the page's HTML, classes and ids.

Changes are A/B tests, written in twigs/<flag>/ where <flag> is exactly the flag setup_experiment
returned (call setup_experiment first; one folder per test):
  twigs/<flag>/<variant>.css  styles for visitors who get the new version (<variant> = the variant key)
  twigs/<flag>/<variant>.js   page changes for them; runs after the page has loaded, as a function body
                              with `twigs` in scope
  twigs/<flag>/track.js       runs for every visitor, both versions: send the test's events with
                              twigs.track('event') or twigs.track('event', number)
In the JS, twigs.variant is the version this visitor got and twigs.flag the flag. Select elements by
what the theme files show and never throw when an element is missing (themes differ per page).
The Twigs app embed in the store loads Flagsmith, picks each visitor's version and runs these files,
so ignore setup_experiment's how_to_wire_it (that is for code repos): don't add Flagsmith, script
tags or theme edits. Nothing is installed or built: call show_preview with the storefront path (for
example "/" or "/products/x") and query '?variant=<variant>' to see the new version.
"""


ShopifyError = SiteError  # kept for callers that name it


def is_shopify(project: dict) -> bool:
    return project["repo_url"].startswith("shopify://")


def shop_of(project: dict) -> str:
    return project["repo_url"].removeprefix("shopify://")


def numeric_id(gid: str) -> str:
    return gid.rsplit("/", 1)[-1]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(seconds) -> str | None:
    return (_now() + timedelta(seconds=int(seconds))).isoformat() if seconds else None


def _expired(stamp: str | None, margin: int = 120) -> bool:
    return bool(stamp) and datetime.fromisoformat(stamp) <= _now() + timedelta(seconds=margin)


def embed_on(settings_data: bytes) -> bool:
    """Is the Twigs app embed switched on in this theme's config/settings_data.json?
    App embeds are listed under current.blocks as "shopify://apps/<app>/blocks/<handle>/<id>"."""
    text = re.sub(r"^\s*/\*.*?\*/", "", settings_data.decode(errors="replace"), flags=re.S)  # Shopify adds a comment header
    try:
        current = json.loads(text).get("current")
    except (ValueError, AttributeError):
        return False
    blocks = current.get("blocks") if isinstance(current, dict) else None
    return any(isinstance(b, dict) and f"/blocks/{EMBED}/" in str(b.get("type", "")) and not b.get("disabled")
               for b in (blocks or {}).values())


def files_of(folder: Path) -> dict[str, str]:
    """The chat's test files, named <flag>/<file> (anything else under twigs/ is ignored)."""
    root = folder / TWIGS_DIR
    out = {}
    for path in sorted(root.rglob("*")) if root.is_dir() else []:
        name = path.relative_to(root).as_posix()
        if path.is_file() and TEST_FILE.match(name):
            out[name] = path.read_text(encoding="utf-8", errors="replace")
    return out


def valid_webhook(body: bytes, given: str, secret: str) -> bool:
    """Shopify signs webhooks: base64 HMAC-SHA256 of the raw body."""
    digest = base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()
    return bool(secret and given) and hmac.compare_digest(digest, given)


def valid_hmac(params: dict[str, str], secret: str) -> bool:
    """Shopify signs the callback: every parameter but hmac, sorted, joined as k=v with &."""
    given = params.get("hmac", "")
    message = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if k not in ("hmac", "signature"))
    digest = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return bool(given) and hmac.compare_digest(digest, given)


class Shopify:
    NOTES = NOTES

    @staticmethod
    def owns(project: dict) -> bool:
        return is_shopify(project)

    def __init__(self, settings: Settings, db: DB, http: httpx.AsyncClient | None = None):
        self.settings, self.db = settings, db
        self.http = http or httpx.AsyncClient(timeout=60)
        self.fernet = Fernet(settings.token_encryption_key.encode()) if settings.token_encryption_key else None
        self.locks: dict[str, asyncio.Lock] = {}
        self.signer = URLSafeTimedSerializer(settings.session_secret)

    @property
    def configured(self) -> bool:
        return bool(self.settings.shopify_client_id and self.settings.shopify_client_secret and self.fernet)

    def _seal(self, value: str | None) -> str | None:
        return self.fernet.encrypt(value.encode()).decode() if value else None

    def _open(self, value: str | None) -> str | None:
        if not value:
            return None
        try:
            return self.fernet.decrypt(value.encode()).decode()
        except InvalidToken:
            return None  # the encryption key changed: treat as disconnected

    # ------------------------------------------------------------ tokens

    async def _token_request(self, shop: str, **data) -> dict:
        resp = await self.http.post(
            f"https://{shop}/admin/oauth/access_token",
            headers={"accept": "application/json"},
            data={"client_id": self.settings.shopify_client_id, "client_secret": self.settings.shopify_client_secret, **data},
        )
        if resp.status_code >= 400:
            raise NotConnected(resp.text[:200])
        body = resp.json()
        if "access_token" not in body:
            raise NotConnected(str(body)[:200])
        return body

    def store_tokens(self, user: str, shop: str, tok: dict) -> None:
        self.db.save_shopify_store(
            user, shop,
            access_token=self._seal(tok["access_token"]),
            access_expires_at=_in(tok.get("expires_in")),
            refresh_token=self._seal(tok.get("refresh_token")),
            refresh_expires_at=_in(tok.get("refresh_token_expires_in")),
            scope=tok.get("scope"),
        )

    async def token(self, user: str, shop: str) -> str:
        """A working access token for this store, refreshed if it is about to expire."""
        store = self.db.shopify_store(user, shop)
        if not store or not self.fernet:
            raise NotConnected
        access = self._open(store["access_token"])
        if access and not _expired(store["access_expires_at"]):
            return access
        refresh = self._open(store["refresh_token"])
        if not refresh or _expired(store["refresh_expires_at"], margin=0):
            raise NotConnected
        async with self.locks.setdefault(f"token:{user}:{shop}", asyncio.Lock()):  # a refresh replaces the refresh token
            store = self.db.shopify_store(user, shop)
            if not _expired(store["access_expires_at"]):
                return self._open(store["access_token"])
            tok = await self._token_request(shop, grant_type="refresh_token", refresh_token=self._open(store["refresh_token"]))
            self.store_tokens(user, shop, tok)
            return tok["access_token"]

    def storefront_password(self, user: str, shop: str) -> str | None:
        store = self.db.shopify_store(user, shop)
        return self._open(store["storefront_password"]) if store else None

    async def graphql(self, user: str, shop: str, query: str, variables: dict | None = None) -> dict:
        resp = await self.http.post(
            f"https://{shop}/admin/api/{API_VERSION}/graphql.json",
            headers={"X-Shopify-Access-Token": await self.token(user, shop), "content-type": "application/json"},
            json={"query": query, "variables": variables or {}},
        )
        if resp.status_code == 401:
            raise NotConnected
        if resp.status_code >= 400:
            raise ShopifyError(f"Shopify said {resp.status_code}: {resp.text[:200]}")
        body = resp.json()
        if body.get("errors"):
            raise ShopifyError(f"Shopify said: {str(body['errors'])[:300]}")
        return body["data"]

    @staticmethod
    def _user_errors(result: dict) -> None:
        if result.get("userErrors"):
            raise ShopifyError("; ".join(e.get("message", "") for e in result["userErrors"]))

    # ------------------------------------------------------------ themes

    async def main_theme(self, user: str, shop: str) -> str:
        data = await self.graphql(user, shop, "{ themes(first: 1, roles: [MAIN]) { nodes { id } } }")
        nodes = data["themes"]["nodes"]
        if not nodes:
            raise ShopifyError("this store has no published theme")
        return nodes[0]["id"]

    async def read_files(self, user: str, shop: str, theme_id: str, names: list[str] | None = None) -> dict[str, bytes]:
        query = """query($id: ID!, $after: String, $names: [String!]) { theme(id: $id) { files(first: 250, after: $after, filenames: $names) {
          nodes { filename body {
            ... on OnlineStoreThemeFileBodyText { content }
            ... on OnlineStoreThemeFileBodyBase64 { contentBase64 }
            ... on OnlineStoreThemeFileBodyUrl { url } } }
          pageInfo { hasNextPage endCursor } } } }"""
        out: dict[str, bytes] = {}
        after = None
        while True:
            files = (await self.graphql(user, shop, query, {"id": theme_id, "after": after, "names": names}))["theme"]["files"]
            for f in files["nodes"]:
                body = f.get("body") or {}
                if "content" in body:
                    out[f["filename"]] = body["content"].encode()
                elif "contentBase64" in body:
                    out[f["filename"]] = base64.b64decode(body["contentBase64"])
                elif body.get("url"):
                    out[f["filename"]] = (await self.http.get(body["url"])).content
            if not files["pageInfo"]["hasNextPage"]:
                return out
            after = files["pageInfo"]["endCursor"]

    # ------------------------------------------------------------ projects: the theme as a repo

    async def sync_base(self, project: dict, user: str) -> None:
        """Make the project's base folder a git copy of the live theme, committed on branch "live"."""
        shop = shop_of(project)
        files = await self.read_files(user, shop, await self.main_theme(user, shop))
        _, config = await self.installation(user, shop)
        files = {n: b for n, b in files.items() if not n.startswith(f"{TWIGS_DIR}/")}
        files |= {f"{TWIGS_DIR}/{n}": c.encode() for n, c in config.get("files", {}).items()}  # what's published
        await sites.snapshot(Path(project["directory"]), files, f"live theme of {shop}")

    @staticmethod
    async def changed(folder: Path) -> list[str]:
        """Test files this chat added, edited or deleted (theme files are reference only and never go up)."""
        return [n for n in await sites.changed(folder)
                if n.startswith(f"{TWIGS_DIR}/") and TEST_FILE.match(n.removeprefix(f"{TWIGS_DIR}/"))]

    # ------------------------------------------------------------ the app embed and its metafield

    async def installation(self, user: str, shop: str) -> tuple[str, dict]:
        """Twigs' app installation id on this store and the published config ({"env", "files"})."""
        q = f'{{ currentAppInstallation {{ id metafield(namespace: "{METAFIELD_NS}", key: "{METAFIELD_KEY}") {{ value }} }} }}'
        inst = (await self.graphql(user, shop, q))["currentAppInstallation"]
        raw = (inst.get("metafield") or {}).get("value")
        try:
            config = json.loads(raw) if raw else {}
        except ValueError:
            config = {}
        return inst["id"], config if isinstance(config, dict) else {}

    async def save_config(self, user: str, shop: str, owner: str, config: dict) -> None:
        value = json.dumps(config, separators=(",", ":"))
        if len(value.encode()) > MAX_CONFIG:
            raise SiteError("the store's published tests are too big; make this test's files smaller")
        mutation = """mutation($m: [MetafieldsSetInput!]!) {
          metafieldsSet(metafields: $m) { metafields { id } userErrors { field message } } }"""
        self._user_errors((await self.graphql(user, shop, mutation, {"m": [{
            "ownerId": owner, "namespace": METAFIELD_NS, "key": METAFIELD_KEY, "type": "json", "value": value}]}))["metafieldsSet"])

    async def embed(self, user: str, shop: str) -> dict:
        """Is the app embed on in the live theme, and the theme-editor link that switches it on (merchant clicks Save)."""
        theme = await self.main_theme(user, shop)
        data = (await self.read_files(user, shop, theme, ["config/settings_data.json"])).get("config/settings_data.json", b"")
        # the live theme's id, not "current": after a theme switch "current" can open a draft
        url = (f"https://{shop}/admin/themes/{numeric_id(theme)}/editor?context=apps"
               f"&activateAppId={self.settings.shopify_client_id}/{EMBED}")
        return {"on": embed_on(data), "turn_on_url": url}

    async def _need_embed(self, user: str, shop: str) -> None:
        status = await self.embed(user, shop)
        if not status["on"]:
            raise SiteError("Twigs isn't switched on in this store's theme yet. Ask them to open "
                            f"{status['turn_on_url']} , check Twigs is on and click Save, then try again")

    async def needs_password(self, user: str, shop: str) -> bool:
        """True when the store shows visitors a password page and we don't have the password."""
        if self.storefront_password(user, shop):
            return False
        try:
            resp = await self.http.get(f"https://{shop}/", follow_redirects=True)
        except httpx.HTTPError:
            return False
        return resp.url.path.rstrip("/").endswith("/password")

    async def preview_urls(self, chat: dict, project: dict, path: str, query: str) -> dict:
        """Before: the live store with tests off. After: the live store showing this chat's files (only to whoever has the link)."""
        user, shop = chat["user_email"], shop_of(project)
        if await self.needs_password(user, shop):
            raise SiteError("this store shows visitors a password page. Ask them to add the store password on the "
                            "Connections page (Shopify row), then try the preview again")
        await self._need_embed(user, shop)
        token = self.signer.dumps(chat["id"], salt="shopify-preview")
        extra = ("&" + query[1:]) if query else ""
        return {"before": f"https://{shop}{path}?twigs_off=1", "after": f"https://{shop}{path}?twigs_preview={token}{extra}",
                "password": self.storefront_password(user, shop)}

    def preview_config(self, chat: dict, project: dict) -> dict:
        """What the embed runs in a preview: this chat's files, with its own test forced by ?variant=."""
        env = self.db.flagsmith_env(project["slug"]) or {}
        exp = self.db.experiment(chat["id"]) or {}
        return {"env": env.get("environment_key"), "files": files_of(Path(chat["directory"])), "preview": {"flag": exp.get("flag")}}

    async def publish(self, chat: dict, project: dict, message: str) -> dict:
        """Put the chat's test files in the store's twigs.config metafield, next to the tests already there."""
        user, shop, folder = chat["user_email"], shop_of(project), Path(chat["directory"])
        names = await self.changed(folder)
        if not names:
            return {"error": "There are no changes to publish yet.", "plain": True}
        await self._need_embed(user, shop)
        async with self.locks.setdefault(f"publish:{shop}", asyncio.Lock()):  # read-modify-write of one metafield
            owner, config = await self.installation(user, shop)
            files, mine = dict(config.get("files") or {}), files_of(folder)
            for name in names:
                rel = name.removeprefix(f"{TWIGS_DIR}/")
                if rel in mine:
                    files[rel] = mine[rel]
                else:
                    files.pop(rel, None)  # deleted in this chat
            env = self.db.flagsmith_env(project["slug"]) or {}
            await self.save_config(user, shop, owner, {"env": env.get("environment_key") or config.get("env"), "files": files})
        await sites.record(folder, message)
        return {"kind": "live", "site": "shopify", "live_url": f"https://{shop}/", "state": "ready", "files": names}


def forget_shop(db: DB, shop: str) -> None:
    """Shopify's shop/redact (48 h after uninstall): drop the store's tokens and every copy of its theme."""
    for p in db.projects():
        if p["repo_url"] == f"shopify://{shop}":
            for c in db.chats(p["slug"], p["created_by"]):
                shutil.rmtree(c["directory"], ignore_errors=True)
            shutil.rmtree(p["directory"], ignore_errors=True)
    db.delete_shop(shop)


# ---------------------------------------------------------------- routes

class Password(BaseModel):
    password: str = Field(max_length=200)


def _slugify(name: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9-]", "-", name.lower())).strip("-")[:48] or "store"


def project_for_store(settings: Settings, db: DB, user: str, shop: str) -> str:
    """The store's project for this user, made on first connect. Returns its slug."""
    existing = next((p for p in db.projects(user) if p["repo_url"] == f"shopify://{shop}"), None)
    if existing:
        return existing["slug"]
    name = shop.removesuffix(".myshopify.com")
    taken = {p["slug"] for p in db.projects()}
    slug, n = _slugify(name), 2
    while slug in taken:
        slug, n = f"{_slugify(name)}-{n}", n + 1
    db.add_project(slug, name, f"shopify://{shop}", str(settings.workspaces_dir / slug), user, full_name=shop)
    return slug


def build_router(settings: Settings, db: DB, shopify: Shopify, current_user) -> APIRouter:
    router = APIRouter()
    signer = URLSafeTimedSerializer(settings.session_secret)

    def base(request: Request) -> str:
        return settings.base_for(request.headers.get("x-forwarded-host") or request.headers.get("host"))

    def back(request: Request, result: str) -> RedirectResponse:
        resp = RedirectResponse(f"{base(request)}/connect?shopify={result}", status_code=302)
        resp.delete_cookie(STATE_COOKIE, path="/")
        return resp

    def shop_or_400(shop: str) -> str:
        shop = shop.strip().lower().removeprefix("https://").rstrip("/")
        if "." not in shop:
            shop += ".myshopify.com"
        if not SHOP.match(shop):
            raise HTTPException(400, "Use your store's .myshopify.com address")
        return shop

    @router.get("/auth/shopify")
    def connect(request: Request, shop: str) -> RedirectResponse:
        """Connect from Connections, or Shopify's install/launch (the app URL; Shopify adds ?shop=&hmac=...).
        Signed out? Sign in first, then come back here; OAuth itself proves who owns the store."""
        shop = shop_or_400(shop)
        try:
            user = current_user(request)
        except HTTPException:
            back_here = f"/auth/shopify?{urlencode({'shop': shop})}"
            return RedirectResponse(f"{base(request)}/auth/google?next={quote(back_here, safe='')}", status_code=302)
        if not shopify.configured:
            return back(request, "unconfigured")
        state = secrets.token_urlsafe(24)
        query = urlencode({
            "client_id": settings.shopify_client_id, "scope": SCOPES,
            "redirect_uri": f"{base(request)}/auth/shopify/callback", "state": state,
        })
        resp = RedirectResponse(f"https://{shop}/admin/oauth/authorize?{query}", status_code=302)
        resp.set_cookie(
            STATE_COOKIE, signer.dumps({"state": state, "user": user["email"], "shop": shop}, salt="shopify-state"),
            max_age=STATE_MAX_AGE, httponly=True, secure=base(request).startswith("https://"), samesite="lax", path="/",
        )
        return resp

    @router.get("/auth/shopify/callback")
    async def callback(request: Request, user: dict = Depends(current_user)) -> RedirectResponse:
        params = dict(request.query_params)
        try:
            saved = signer.loads(request.cookies.get(STATE_COOKIE, ""), salt="shopify-state", max_age=STATE_MAX_AGE)
        except BadSignature:
            return back(request, "expired")
        if (saved["user"] != user["email"] or saved["shop"] != params.get("shop")
                or not secrets.compare_digest(saved["state"], params.get("state", ""))):
            return back(request, "expired")
        if not valid_hmac(params, settings.shopify_client_secret) or not SHOP.match(params.get("shop", "")) or not params.get("code"):
            return back(request, "denied")
        try:
            tok = await shopify._token_request(params["shop"], code=params["code"], expiring="1")
        except (NotConnected, httpx.HTTPError):
            return back(request, "failed")
        shopify.store_tokens(user["email"], params["shop"], tok)
        slug = project_for_store(settings, db, user["email"], params["shop"])  # one step: connected = ready to use
        resp = RedirectResponse(f"{base(request)}/home/{slug}", status_code=302)
        resp.delete_cookie(STATE_COOKIE, path="/")
        return resp

    @router.get("/api/shopify")
    async def stores(user: dict = Depends(current_user)) -> dict:
        projects = {p["repo_url"]: p["slug"] for p in db.projects(user["email"]) if p["repo_url"].startswith("shopify://")}
        out = []
        for s in db.shopify_stores(user["email"]):
            try:
                embed = await shopify.embed(user["email"], s["shop"])
            except (NotConnected, SiteError, httpx.HTTPError):
                embed = {"on": None, "turn_on_url": None}  # unknown: don't block the page on Shopify
            out.append({"shop": s["shop"], "has_password": bool(s["storefront_password"]), "since": s["connected_at"],
                        "project": projects.get(f"shopify://{s['shop']}"), "embed_on": embed["on"],
                        "turn_on_url": embed["turn_on_url"]})
        return {"configured": shopify.configured, "stores": out}

    @router.get("/api/shopify/preview/{token}")
    def preview_feed(token: str, shop: str = "") -> JSONResponse:
        """Read by the app embed on the storefront (any domain the store uses), so no login: the signed token is the key.
        The embed sends its own store (window.Shopify.shop), so a preview link can't run one store's code on another."""
        try:
            chat_id = shopify.signer.loads(token, salt="shopify-preview", max_age=PREVIEW_MAX_AGE)
        except BadSignature:
            raise HTTPException(404)
        chat = db.chat(chat_id)
        project = db.project(chat["project"]) if chat else None
        if not project or not is_shopify(project) or shop_of(project) != shop:
            raise HTTPException(404)
        return JSONResponse(shopify.preview_config(chat, project),
                            headers={"access-control-allow-origin": "*", "cache-control": "no-store"})

    @router.post("/api/shopify/webhooks")
    async def webhook(request: Request) -> dict:
        """Shopify's mandatory compliance webhooks. Twigs keeps no customer data, so only shop/redact does anything."""
        body = await request.body()
        if not valid_webhook(body, request.headers.get("x-shopify-hmac-sha256", ""), settings.shopify_client_secret):
            raise HTTPException(401)
        if request.headers.get("x-shopify-topic") == "shop/redact":
            try:
                shop = str(json.loads(body).get("shop_domain", ""))
            except (ValueError, AttributeError):
                shop = ""
            if SHOP.match(shop):
                await asyncio.to_thread(forget_shop, db, shop)
        return {"ok": True}

    @router.post("/api/shopify/{shop}/password")
    def set_password(shop: str, body: Password, user: dict = Depends(current_user)) -> dict:
        shop = shop_or_400(shop)
        if not db.shopify_store(user["email"], shop):
            raise HTTPException(404, "Connect this store first")
        db.update_shopify_store(user["email"], shop, storefront_password=shopify._seal(body.password.strip()) or None)
        return {"ok": True}

    @router.post("/api/shopify/{shop}/project", status_code=201)
    async def make_project(shop: str, user: dict = Depends(current_user)) -> dict:
        shop = shop_or_400(shop)
        if not db.shopify_store(user["email"], shop):
            raise HTTPException(404, "Connect this store first")
        return {"slug": project_for_store(settings, db, user["email"], shop)}

    @router.post("/api/shopify/{shop}/disconnect")
    def disconnect(shop: str, user: dict = Depends(current_user)) -> dict:
        db.delete_shopify_store(user["email"], shop_or_400(shop))
        return {"ok": True}

    return router
