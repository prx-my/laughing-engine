"""Connect WordPress sites through the Twigs plugin, and treat the active theme like a repo.

WordPress has no API for theme files, so the Twigs plugin (apps/wordpress-plugin/twigs) adds a
small one: list the theme's files, write a private preview copy for a chat, publish to the live
theme. It syntax-checks every PHP file before writing and backs up what publish replaces.

Connect: in WordPress, Settings → Twigs → "Connect to Twigs" sends the browser here with a
one-time token. We hand that token back to the site server-to-server and get the site key in the
reply, so the key never passes through a browser. The key is stored encrypted.
"""

import asyncio
import base64
import io
import ipaddress
import os
import re
import socket
import zipfile
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response

import sites
from db import DB
from settings import Settings
from sites import NotConnected, SiteError

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "wordpress-plugin" / "twigs"
TEXT_TYPES = {"php", "css", "js", "json", "html", "htm", "txt", "svg", "twig", "md", "xml", "scss"}  # as the plugin
NOTES = """\
This project is a WordPress site's active theme (PHP templates, style.css, functions.php; block
themes also have theme.json, templates/*.html, parts/*.html, patterns/*.php). There is no dev
server and nothing to install: edit the theme files, then call show_preview with the page path
(for example "/" or "/shop/"). It uploads your changes to a private copy of the theme and
screenshots it. The site refuses PHP files that don't parse, so keep PHP valid. Don't touch
wp-config, plugins or the database. Note: in block themes, templates edited in the Site Editor
live in the database and override the theme's files.

A/B tests in WordPress: load Flagsmith's browser build from functions.php with wp_enqueue_script
('https://cdn.jsdelivr.net/npm/@flagsmith/flagsmith@12.6.0/index.js'), which defines window.index;
use `const flagsmith = window.index.default;` in your own script after it, then follow
setup_experiment's steps with that object.
"""


def is_wordpress(project: dict) -> bool:
    return project["repo_url"].startswith("wordpress:")


def site_of(project: dict) -> str:
    return project["repo_url"].removeprefix("wordpress:")


def normalize(site: str) -> str:
    url = urlparse(site.strip())
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
        raise SiteError("that isn't a website address")
    path = url.path if url.path.endswith("/") else url.path + "/"
    port = f":{url.port}" if url.port else ""
    return f"{url.scheme}://{url.hostname.lower()}{port}{path}"


def public_address(site: str) -> bool:
    """False for addresses on private networks: the server mustn't be pointed at its own neighbours.
    WORDPRESS_ALLOW_PRIVATE=1 lifts this for local development against a WordPress on localhost."""
    if os.environ.get("WORDPRESS_ALLOW_PRIVATE") == "1":
        return True
    host = urlparse(site).hostname or ""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    return all(ipaddress.ip_address(i[4][0]).is_global for i in infos)


class WordPress:
    NOTES = NOTES

    @staticmethod
    def owns(project: dict) -> bool:
        return is_wordpress(project)

    def __init__(self, settings: Settings, db: DB, http: httpx.AsyncClient | None = None):
        self.settings, self.db = settings, db
        self.http = http or httpx.AsyncClient(timeout=60, follow_redirects=True)
        self.fernet = Fernet(settings.token_encryption_key.encode()) if settings.token_encryption_key else None

    @property
    def configured(self) -> bool:
        return bool(self.fernet)

    def _key(self, user: str, site: str) -> str:
        row = self.db.wordpress_site(user, site)
        if not row or not self.fernet:
            raise NotConnected
        try:
            return self.fernet.decrypt(row["site_key"].encode()).decode()
        except InvalidToken:
            raise NotConnected

    async def _call(self, site: str, method: str, route: str, key: str | None = None, **kw) -> dict:
        # ?rest_route= works with or without pretty permalinks
        headers = {"accept": "application/json"}
        if key:
            headers |= {"authorization": f"Bearer {key}", "x-twigs-key": key}  # some hosts drop Authorization
        resp = await self.http.request(method, f"{site}?{urlencode({'rest_route': '/twigs/v1/' + route})}", headers=headers, **kw)
        if resp.status_code in (401, 403):
            raise NotConnected(resp.text[:200])
        try:
            body = resp.json()
        except ValueError:
            raise SiteError(f"{site} didn't answer like a site with the Twigs plugin ({resp.status_code})")
        if resp.status_code >= 400:
            raise SiteError(body.get("message") or f"the site said {resp.status_code}")
        return body

    async def connect(self, user: str, site: str, token: str) -> str:
        """Trade the plugin's one-time token for the site key, remember it, and return the site's project slug."""
        site = normalize(site)
        if not await asyncio.to_thread(public_address, site):
            raise SiteError("Twigs can only connect to sites on the public internet")
        body = await self._call(site, "POST", "connect", json={"token": token})
        self.db.save_wordpress_site(user, site, site_key=self.fernet.encrypt(body["key"].encode()).decode(),
                                    name=(body.get("name") or urlparse(site).hostname)[:80])
        return self.project_for(user, site, body.get("name"))

    def project_for(self, user: str, site: str, name: str | None) -> str:
        existing = next((p for p in self.db.projects(user) if p["repo_url"] == f"wordpress:{site}"), None)
        if existing:
            return existing["slug"]
        title = (name or urlparse(site).hostname or "site")[:60]
        base = re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9-]", "-", (urlparse(site).hostname or "site").lower())).strip("-")[:48] or "site"
        taken, slug, n = {p["slug"] for p in self.db.projects()}, base, 2
        while slug in taken:
            slug, n = f"{base}-{n}", n + 1
        self.db.add_project(slug, title, f"wordpress:{site}", str(self.settings.workspaces_dir / slug), user, full_name=site)
        return slug

    # ------------------------------------------------------------ the site connector interface (sites.py)

    async def sync_base(self, project: dict, user: str) -> None:
        site = site_of(project)
        body = await self._call(site, "GET", "files", self._key(user, site))
        files = {name: base64.b64decode(b64) for name, b64 in body["files"].items()}
        await sites.snapshot(Path(project["directory"]), files, f"live theme {body.get('theme', '')} of {site}")

    @staticmethod
    async def changed(folder: Path) -> list[str]:
        return [n for n in await sites.changed(folder) if n.rsplit(".", 1)[-1].lower() in TEXT_TYPES]

    @staticmethod
    def _payload(folder: Path, names: list[str]) -> dict:
        return {n: base64.b64encode((folder / n).read_bytes()).decode() if (folder / n).is_file() else None for n in names}

    async def preview_urls(self, chat: dict, project: dict, path: str, query: str) -> dict:
        user, site, folder = chat["user_email"], site_of(project), Path(chat["directory"])
        state = self.db.get_state(user, project["slug"], f"wp-preview:{chat['id']}") or {"files": []}
        names = sorted(set(await self.changed(folder)) | set(state["files"]))  # reverted files go back too
        body = await self._call(site, "POST", "preview", self._key(user, site),
                                json={"chat": chat["id"], "files": self._payload(folder, names)})
        state["files"] = names
        self.db.put_state(user, project["slug"], f"wp-preview:{chat['id']}", state)
        page = site.rstrip("/") + path
        extra = ("&" + query[1:]) if query else ""
        return {"before": page, "after": f"{page}{'&' if '?' in page else '?'}{body['preview_param']}{extra}", "password": None}

    async def publish(self, chat: dict, project: dict, message: str) -> dict:
        user, site, folder = chat["user_email"], site_of(project), Path(chat["directory"])
        names = await self.changed(folder)
        if not names:
            return {"error": "There are no changes to publish yet.", "plain": True}
        body = await self._call(site, "POST", "publish", self._key(user, site), json={"files": self._payload(folder, names)})
        await sites.record(folder, message)
        return {"kind": "live", "site": "wordpress", "live_url": body.get("live_url") or site, "state": "ready", "files": names}


# ---------------------------------------------------------------- routes

def build_router(settings: Settings, db: DB, wp: WordPress, current_user) -> APIRouter:
    router = APIRouter()

    def base(request: Request) -> str:
        return settings.base_for(request.headers.get("x-forwarded-host") or request.headers.get("host"))

    @router.get("/auth/wordpress")
    async def connect(request: Request, site: str, token: str) -> RedirectResponse:
        """Where the plugin's "Connect to Twigs" button lands. Signed out? Sign in first, then come back here."""
        try:
            user = current_user(request)
        except HTTPException:
            back = f"/auth/wordpress?{urlencode({'site': site, 'token': token})}"
            return RedirectResponse(f"{base(request)}/auth/google?next={quote(back, safe='')}", status_code=302)
        if not wp.configured:
            return RedirectResponse(f"{base(request)}/connect?wordpress=unconfigured", status_code=302)
        try:
            slug = await wp.connect(user["email"], site, token)
        except NotConnected:
            return RedirectResponse(f"{base(request)}/connect?wordpress=expired", status_code=302)
        except (SiteError, httpx.HTTPError):
            return RedirectResponse(f"{base(request)}/connect?wordpress=failed", status_code=302)
        return RedirectResponse(f"{base(request)}/home/{slug}", status_code=302)  # one step: connected = ready to use

    @router.get("/api/wordpress")
    def status(user: dict = Depends(current_user)) -> dict:
        projects = {p["repo_url"]: p["slug"] for p in db.projects(user["email"]) if p["repo_url"].startswith("wordpress:")}
        return {"configured": wp.configured, "sites": [
            {"site": s["site_url"], "name": s["name"], "since": s["connected_at"], "project": projects.get(f"wordpress:{s['site_url']}")}
            for s in db.wordpress_sites(user["email"])
        ]}

    @router.get("/api/wordpress/plugin.zip")
    def plugin() -> Response:
        """The Twigs plugin as an installable zip, built from the repo so it's always current."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(PLUGIN_DIR.rglob("*")):
                if f.is_file():
                    z.write(f, f"twigs/{f.relative_to(PLUGIN_DIR)}")
        return Response(buf.getvalue(), media_type="application/zip",
                        headers={"content-disposition": 'attachment; filename="twigs-wordpress-plugin.zip"'})

    @router.post("/api/wordpress/disconnect")
    def disconnect(body: dict, user: dict = Depends(current_user)) -> dict:
        db.delete_wordpress_site(user["email"], normalize(str(body.get("site", ""))))
        return {"ok": True}

    return router
