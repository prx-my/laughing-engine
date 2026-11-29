"""Connect Shopify stores, and treat a store's live theme like a repo.

- Connect: OAuth authorization code grant with expiring offline tokens (1 h access token,
  90-day refresh token, both replaced on every refresh), stored encrypted like GitHub's.
- A connected store becomes a project whose repo_url is "shopify://<shop>". Its base folder is
  a git copy of the live (MAIN) theme on branch "live"; each chat gets a worktree branch from it,
  exactly like a GitHub project, so the agent just edits theme files.
- Preview: the chat's changed files go to an unpublished copy of the live theme (one per chat),
  and screenshots compare the store with ?preview_theme_id=<copy>.
- Publish: the changed files go to the live theme.

Admin GraphQL only (REST is legacy and not allowed for new public apps). A public app that
edits themes needs Shopify's theme-modification exemption before merchants outside development
stores can use it.
"""

import asyncio
import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field

import workspace as ws
from db import DB
from settings import Settings

API_VERSION = "2026-10"
SCOPES = "read_themes,write_themes"
SHOP = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]*\.myshopify\.com$")
STATE_COOKIE = "le_shopify_state"
STATE_MAX_AGE = 600
THEME_DIRS = {"assets", "blocks", "config", "layout", "locales", "sections", "snippets", "templates"}
BASE_BRANCH = "live"
NOTES = """\
This project is a Shopify store's theme (Liquid: layout/, sections/, snippets/, templates/,
assets/, config/, locales/). There is no dev server and nothing to install or build: edit the
theme files, then call show_preview with the storefront path (for example "/" or "/products/x");
it uploads your changes to a private copy of the theme and screenshots it. Keep files valid
Liquid/JSON.

A/B tests in a theme: there is no npm, so load Flagsmith's browser build in layout/theme.liquid:
  <script src="https://cdn.jsdelivr.net/npm/@flagsmith/flagsmith@12.6.0/index.js"></script>
It defines window.index; use `const flagsmith = window.index.default;` right after it (copy it to
your own name, since "index" is generic), then follow setup_experiment's steps with that object.
"""


class NotConnected(Exception):
    """No usable Shopify connection for this store (never connected, or it expired)."""


class ShopifyError(Exception):
    pass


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


def valid_hmac(params: dict[str, str], secret: str) -> bool:
    """Shopify signs the callback: every parameter but hmac, sorted, joined as k=v with &."""
    given = params.get("hmac", "")
    message = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if k not in ("hmac", "signature"))
    digest = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return bool(given) and hmac.compare_digest(digest, given)


class Shopify:
    def __init__(self, settings: Settings, db: DB, http: httpx.AsyncClient | None = None):
        self.settings, self.db = settings, db
        self.http = http or httpx.AsyncClient(timeout=60)
        self.fernet = Fernet(settings.token_encryption_key.encode()) if settings.token_encryption_key else None
        self.locks: dict[str, asyncio.Lock] = {}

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

    async def read_files(self, user: str, shop: str, theme_id: str) -> dict[str, bytes]:
        query = """query($id: ID!, $after: String) { theme(id: $id) { files(first: 250, after: $after) {
          nodes { filename body {
            ... on OnlineStoreThemeFileBodyText { content }
            ... on OnlineStoreThemeFileBodyBase64 { contentBase64 }
            ... on OnlineStoreThemeFileBodyUrl { url } } }
          pageInfo { hasNextPage endCursor } } } }"""
        out: dict[str, bytes] = {}
        after = None
        while True:
            files = (await self.graphql(user, shop, query, {"id": theme_id, "after": after}))["theme"]["files"]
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

    async def write_files(self, user: str, shop: str, theme_id: str, files: dict[str, bytes]) -> None:
        mutation = """mutation($id: ID!, $files: [OnlineStoreThemeFilesUpsertFileInput!]!) {
          themeFilesUpsert(themeId: $id, files: $files) { job { id } userErrors { field message } } }"""
        names = sorted(files)
        for i in range(0, len(names), 50):  # Shopify takes at most 50 files per call
            batch = []
            for name in names[i:i + 50]:
                raw = files[name]
                try:
                    batch.append({"filename": name, "body": {"type": "TEXT", "value": raw.decode()}})
                except UnicodeDecodeError:
                    batch.append({"filename": name, "body": {"type": "BASE64", "value": base64.b64encode(raw).decode()}})
            result = (await self.graphql(user, shop, mutation, {"id": theme_id, "files": batch}))["themeFilesUpsert"]
            self._user_errors(result)
            if result.get("job"):
                await self._wait_for_job(user, shop, result["job"]["id"])

    async def _wait_for_job(self, user: str, shop: str, job_id: str, timeout: float = 60) -> None:
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            job = (await self.graphql(user, shop, "query($id: ID!) { job(id: $id) { done } }", {"id": job_id}))["job"]
            if not job or job.get("done"):
                return
            await asyncio.sleep(1)

    async def delete_files(self, user: str, shop: str, theme_id: str, names: list[str]) -> None:
        if not names:
            return
        mutation = """mutation($id: ID!, $files: [String!]!) {
          themeFilesDelete(themeId: $id, files: $files) { deletedThemeFiles { filename } userErrors { field message } } }"""
        for i in range(0, len(names), 50):
            self._user_errors((await self.graphql(user, shop, mutation, {"id": theme_id, "files": names[i:i + 50]}))["themeFilesDelete"])

    async def duplicate(self, user: str, shop: str, theme_id: str, name: str) -> str:
        mutation = """mutation($id: ID!, $name: String) {
          themeDuplicate(id: $id, name: $name) { newTheme { id } userErrors { field message } } }"""
        result = (await self.graphql(user, shop, mutation, {"id": theme_id, "name": name}))["themeDuplicate"]
        self._user_errors(result)
        new_id = result["newTheme"]["id"]
        for _ in range(60):  # a copy is ready once Shopify finishes processing it
            theme = (await self.graphql(user, shop, "query($id: ID!) { theme(id: $id) { processing processingFailed } }", {"id": new_id}))["theme"]
            if theme and theme.get("processingFailed"):
                raise ShopifyError("Shopify couldn't copy the theme")
            if theme and not theme.get("processing"):
                return new_id
            await asyncio.sleep(2)
        raise ShopifyError("Shopify is still copying the theme; try again in a minute")

    # ------------------------------------------------------------ projects: the theme as a repo

    async def sync_base(self, project: dict, user: str) -> None:
        """Make the project's base folder a git copy of the live theme, committed on branch "live"."""
        shop, base = shop_of(project), Path(project["directory"])
        files = await self.read_files(user, shop, await self.main_theme(user, shop))
        if not (base / ".git").exists():
            base.mkdir(parents=True, exist_ok=True)
            await ws.git(base, "init", "--quiet", "-b", BASE_BRANCH)
            await ws.git(base, "config", "user.name", "Twigs")
            await ws.git(base, "config", "user.email", "twigs@vertexfold.com")
        for old in (await ws.git(base, "ls-files")).splitlines():
            if old and old not in files:
                (base / old).unlink(missing_ok=True)
        for name, raw in files.items():
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        await ws.git(base, "add", "-A")
        if await ws.git(base, "status", "--porcelain"):
            await ws.git(base, "commit", "--quiet", "-m", f"live theme of {shop}")

    @staticmethod
    async def changed(folder: Path) -> list[str]:
        """Theme files this chat changed (added, edited or deleted) since it branched from the live theme."""
        await ws.git(folder, "add", "-A")
        start = await ws.git(folder, "merge-base", "HEAD", BASE_BRANCH)
        names = (await ws.git(folder, "diff", "--cached", "--name-only", "--no-renames", start)).splitlines()
        return [n for n in names if n.split("/", 1)[0] in THEME_DIRS]

    async def _push(self, user: str, shop: str, theme_id: str, folder: Path, names: list[str]) -> None:
        present = {n: (folder / n).read_bytes() for n in names if (folder / n).is_file()}
        await self.write_files(user, shop, theme_id, present)
        await self.delete_files(user, shop, theme_id, [n for n in names if n not in present])

    async def needs_password(self, user: str, shop: str) -> bool:
        """True when the store shows visitors a password page and we don't have the password."""
        if self.storefront_password(user, shop):
            return False
        try:
            resp = await self.http.get(f"https://{shop}/", follow_redirects=True)
        except httpx.HTTPError:
            return False
        return resp.url.path.rstrip("/").endswith("/password")

    async def preview(self, chat: dict, project: dict) -> str:
        """Upload the chat's changes to its own unpublished copy of the theme; return that copy's numeric id."""
        user, shop, folder = chat["user_email"], shop_of(project), Path(chat["directory"])
        state = self.db.get_state(user, project["slug"], f"shopify-preview:{chat['id']}") or {}
        if not state.get("theme_id"):
            name = f"Twigs preview {chat['id']}"
            state = {"theme_id": await self.duplicate(user, shop, await self.main_theme(user, shop), name), "files": []}
        # files changed before but now back to the original must be uploaded again too
        names = sorted(set(await self.changed(folder)) | set(state["files"]))
        await self._push(user, shop, state["theme_id"], folder, names)
        state["files"] = names
        self.db.put_state(user, project["slug"], f"shopify-preview:{chat['id']}", state)
        return numeric_id(state["theme_id"])

    async def publish(self, chat: dict, project: dict, message: str) -> dict:
        """Put the chat's changed files on the live theme."""
        user, shop, folder = chat["user_email"], shop_of(project), Path(chat["directory"])
        names = await self.changed(folder)
        if not names:
            return {"error": "There are no changes to publish yet."}
        await self._push(user, shop, await self.main_theme(user, shop), folder, names)
        await ws.git(folder, "-c", "user.name=Twigs", "-c", "user.email=twigs@vertexfold.com", "commit", "--quiet", "-m", message)
        return {"kind": "live", "live_url": f"https://{shop}/", "state": "ready", "files": names}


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
    def connect(request: Request, shop: str, user: dict = Depends(current_user)) -> RedirectResponse:
        if not shopify.configured:
            return back(request, "unconfigured")
        shop = shop_or_400(shop)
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
        resp = RedirectResponse(f"{base(request)}/p/{slug}", status_code=302)
        resp.delete_cookie(STATE_COOKIE, path="/")
        return resp

    @router.get("/api/shopify")
    def stores(user: dict = Depends(current_user)) -> dict:
        projects = {p["repo_url"]: p["slug"] for p in db.projects(user["email"]) if p["repo_url"].startswith("shopify://")}
        return {"configured": shopify.configured, "stores": [
            {"shop": s["shop"], "has_password": bool(s["storefront_password"]), "since": s["connected_at"],
             "project": projects.get(f"shopify://{s['shop']}")}
            for s in db.shopify_stores(user["email"])
        ]}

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
