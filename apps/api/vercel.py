"""Connect Vercel (the Twig Bot integration) and give every GitHub project its own Vercel project.

- Connect: Vercel has no plain OAuth login for this, so it is an Integration. Its install page
  (https://vercel.com/integrations/<slug>/new) sends the person back to /auth/vercel/callback with
  a `code`; we trade it at /v2/oauth/access_token for a token scoped to the account or team they
  picked. Twig Bot issues short-lived tokens (about an hour), so we keep the installation id and get a
  fresh one when needed (client_credentials + installation_id), with a retry if Vercel rejects one early.
  Stored encrypted (Fernet), like GitHub's.
- Projects: when a repo is added (or Vercel is connected after), we reuse the Vercel project
  already linked to that repo, else create one linked to it. Either way previews are made public
  (Deployment Protection off for previews), so anyone with the live link, the screenshots and the
  simulated visitors can open them.
- Live link: Vercel builds every pushed branch; we read that branch's newest deployment from
  Vercel's API and use its branch address (stable across pushes), falling back to its own URL.
"""

import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer

from db import DB
from present import PersonError
from settings import Settings

API = "https://api.vercel.com"
STATE_COOKIE = "le_vercel_state"
STATE_MAX_AGE = 900
SAFE_NEXT = re.compile(r"^/[A-Za-z0-9/_?=&.-]*$")
GITHUB_APP = "https://github.com/apps/vercel/installations/select_target"


class NotConnected(Exception):
    """No usable Vercel connection for this user."""


class VercelError(Exception):
    """Vercel refused something. Its message is for the log (and the agent), not for the person."""


class VercelNeedsAccess(VercelError, PersonError):
    """Vercel's GitHub app can't see the repo: the person can fix it, so the message is for them."""


SETUP_FAILED = "Vercel couldn't set up a project for this repo. Try connecting Vercel again."


def shown(err: Exception) -> str:
    """What the Connections page may say about a Vercel failure."""
    return str(err) if isinstance(err, PersonError) else SETUP_FAILED


def _name(full_name: str) -> str:
    """A valid Vercel project name from owner/repo (lowercase, a-z0-9 . _ -, at most 100)."""
    repo = full_name.split("/", 1)[-1]
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9._-]", "-", repo.lower())).strip("-.")[:100] or "site"


class Vercel:
    def __init__(self, settings: Settings, db: DB, http: httpx.AsyncClient | None = None):
        self.settings, self.db = settings, db
        self.http = http or httpx.AsyncClient(timeout=30)
        self.fernet = Fernet(settings.token_encryption_key.encode()) if settings.token_encryption_key else None

    @property
    def configured(self) -> bool:
        s = self.settings
        return bool(s.vercel_client_id and s.vercel_client_secret and s.vercel_integration_slug and self.fernet)

    def install_url(self, state: str) -> str:
        return f"https://vercel.com/integrations/{self.settings.vercel_integration_slug}/new?state={quote(state)}"

    def _seal(self, value: str) -> str:
        return self.fernet.encrypt(value.encode()).decode()

    def _open(self, value: str | None) -> str | None:
        if not value or not self.fernet:
            return None
        try:
            return self.fernet.decrypt(value.encode()).decode()
        except InvalidToken:
            return None

    def connected(self, user: str) -> bool:
        acct = self.db.vercel_account(user)
        return bool(acct and self._open(acct["access_token"]))

    # ------------------------------------------------------------ API

    async def exchange(self, code: str, redirect_uri: str) -> dict:
        resp = await self.http.post(f"{API}/v2/oauth/access_token", data={
            "client_id": self.settings.vercel_client_id, "client_secret": self.settings.vercel_client_secret,
            "code": code, "redirect_uri": redirect_uri,
        })
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code >= 400 or "access_token" not in body:
            raise VercelError(str(body.get("error_description") or body.get("error") or resp.text)[:200])
        return body

    @staticmethod
    def _expiry(tok: dict) -> str | None:
        """When a token stops working, kept with a 2-minute margin; None when Vercel doesn't say."""
        seconds = tok.get("expires_in")
        return (datetime.now(timezone.utc) + timedelta(seconds=int(seconds) - 120)).isoformat() if seconds else None

    async def renew(self, user: str) -> str:
        """A fresh short-lived token for this user's installation (client_credentials + installation_id)."""
        acct = self.db.vercel_account(user)
        if not acct or not acct.get("configuration_id"):
            raise NotConnected
        resp = await self.http.post(f"{API}/v2/oauth/access_token", data={
            "grant_type": "client_credentials", "installation_id": acct["configuration_id"],
            "client_id": self.settings.vercel_client_id, "client_secret": self.settings.vercel_client_secret,
        })
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code >= 400 or "access_token" not in body:
            raise NotConnected  # the integration was removed, or the installation is gone
        self.db.update_vercel_account(user, access_token=self._seal(body["access_token"]), access_expires_at=self._expiry(body))
        return body["access_token"]

    async def token(self, user: str) -> str:
        acct = self.db.vercel_account(user)
        token = self._open(acct["access_token"]) if acct else None
        if not acct:
            raise NotConnected
        expires = acct.get("access_expires_at")
        if token and not (expires and datetime.fromisoformat(expires) <= datetime.now(timezone.utc)):
            return token
        return await self.renew(user)

    async def api(self, user: str, method: str, path: str, params: dict | None = None, **kw) -> httpx.Response:
        acct = self.db.vercel_account(user)
        if not acct:
            raise NotConnected
        params = dict(params or {})
        if acct.get("team_id"):
            params["teamId"] = acct["team_id"]
        for attempt in range(2):
            token = await self.token(user) if attempt == 0 else await self.renew(user)
            resp = await self.http.request(method, API + path, params=params,
                                           headers={"authorization": f"Bearer {token}"}, **kw)
            rejected = resp.status_code == 401 or (resp.status_code == 403 and "invalidToken" in resp.text)
            if not rejected:
                return resp  # a rejected token gets one fresh try
        raise NotConnected

    @staticmethod
    def _error(resp: httpx.Response) -> str:
        try:
            err = resp.json().get("error") or {}
            return err.get("message") or resp.text[:200]
        except ValueError:
            return resp.text[:200]

    async def account_name(self, user: str) -> str | None:
        acct = self.db.vercel_account(user)
        if acct and acct.get("team_id"):
            resp = await self.api(user, "GET", f"/v2/teams/{acct['team_id']}")
            return (resp.json() or {}).get("slug") if resp.status_code == 200 else None
        resp = await self.api(user, "GET", "/v2/user")
        return ((resp.json() or {}).get("user") or {}).get("username") if resp.status_code == 200 else None

    # ------------------------------------------------------------ projects

    async def find_project(self, user: str, full_name: str) -> dict | None:
        resp = await self.api(user, "GET", "/v10/projects", {"repoUrl": f"https://github.com/{full_name}", "limit": "5"})
        if resp.status_code != 200:
            return None
        for p in (resp.json() or {}).get("projects", []):
            link = p.get("link") or {}
            if link.get("type") == "github" and f"{link.get('org')}/{link.get('repo')}".lower() == full_name.lower():
                return p
        return None

    async def create_project(self, user: str, full_name: str) -> dict:
        base = _name(full_name)
        for attempt in range(4):
            name = base if attempt == 0 else f"{base}-{secrets.token_hex(2)}"
            resp = await self.api(user, "POST", "/v11/projects", json={
                "name": name, "gitRepository": {"type": "github", "repo": full_name},
            })
            if resp.status_code < 300:
                return resp.json()
            message = self._error(resp)
            if resp.status_code == 409 and "already exists" in message.lower():
                continue  # the name is taken in this account: try a suffix
            low = message.lower()
            if ("github" in low and ("install" in low or "access" in low)) or "repository" in low:
                raise VercelNeedsAccess(
                    f"Vercel can't see {full_name} yet. Give Vercel's GitHub app access to it ({GITHUB_APP}), then try again.")
            raise VercelError(f"Vercel said: {message}")
        raise VercelError("Couldn't find a free project name on Vercel")

    async def make_public(self, user: str, project_id: str) -> None:
        """Previews open for anyone with the link: no Vercel login wall in front of them."""
        await self.api(user, "PATCH", f"/v9/projects/{project_id}", json={"ssoProtection": None, "passwordProtection": None})

    async def ensure_project(self, user: str, slug: str, full_name: str) -> dict:
        """This app project's Vercel project: remembered, else the one linked to the repo, else a new one."""
        known = self.db.get_state(user, slug, "vercel")
        if known and known.get("project_id"):
            resp = await self.api(user, "GET", f"/v9/projects/{known['project_id']}")
            if resp.status_code == 200:
                return known
        found = await self.find_project(user, full_name)
        project, created = (found, False) if found else (await self.create_project(user, full_name), True)
        await self.make_public(user, project["id"])
        state = {"project_id": project["id"], "name": project["name"], "created": created}
        self.db.put_state(user, slug, "vercel", state)
        return state

    async def branch_url(self, user: str, slug: str, full_name: str, branch: str) -> tuple[str | None, str]:
        """The live link of this branch's newest deployment, and where it stands: ready, building, failed or waiting."""
        proj = await self.ensure_project(user, slug, full_name)
        resp = await self.api(user, "GET", "/v6/deployments", {"projectId": proj["project_id"], "branch": branch, "limit": "5"})
        if resp.status_code != 200:
            return None, "waiting"
        deps = [d for d in (resp.json() or {}).get("deployments", [])
                if ((d.get("meta") or {}).get("githubCommitRef") in (None, branch))]
        if not deps:
            return None, "waiting"
        dep = deps[0]  # newest first
        state = (dep.get("state") or dep.get("readyState") or "").upper()
        if state in ("ERROR", "CANCELED"):
            return None, "failed"
        if state != "READY":
            return None, "building"
        detail = await self.api(user, "GET", f"/v13/deployments/{dep['uid']}")
        aliases = (detail.json() or {}).get("alias") or [] if detail.status_code == 200 else []
        stable = next((a for a in aliases if "-git-" in a), None)
        return f"https://{stable or dep['url']}", "ready"


def github_repo(project: dict) -> str | None:
    if project.get("full_name") and not project["repo_url"].startswith(("shopify://", "wordpress://")):
        return project["full_name"]
    m = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?$", project["repo_url"])
    return m.group(1) if m else None


def own_repos(db: DB, user: str) -> list[tuple[dict, str]]:
    """GitHub projects this user works on as their own: ones they added, and seeded ones in their GitHub account."""
    login = ((db.github_account(user) or {}).get("login") or "").lower()
    out = []
    for p in db.projects(user):
        full = github_repo(p)
        if full and (p["created_by"] == user or (login and full.split("/")[0].lower() == login)):
            out.append((p, full))
    return out


# ---------------------------------------------------------------- routes

def build_router(settings: Settings, db: DB, vercel: Vercel, current_user) -> APIRouter:
    router = APIRouter()
    signer = URLSafeTimedSerializer(settings.session_secret)

    def base(request: Request) -> str:
        return settings.base_for(request.headers.get("x-forwarded-host") or request.headers.get("host"))

    def back(request: Request, next_path: str, result: str) -> RedirectResponse:
        sep = "&" if "?" in next_path else "?"
        resp = RedirectResponse(f"{base(request)}{next_path}{sep}vercel={result}", status_code=302)
        resp.delete_cookie(STATE_COOKIE, path="/")
        return resp

    @router.get("/auth/vercel")
    def connect(request: Request, next: str = "/connect", user: dict = Depends(current_user)) -> RedirectResponse:
        next_path = next if SAFE_NEXT.match(next) else "/connect"
        if not vercel.configured:
            return back(request, next_path, "unconfigured")
        state = secrets.token_urlsafe(24)
        resp = RedirectResponse(vercel.install_url(state), status_code=302)
        resp.set_cookie(
            STATE_COOKIE, signer.dumps({"state": state, "user": user["email"], "next": next_path}, salt="vercel-state"),
            max_age=STATE_MAX_AGE, httponly=True, secure=base(request).startswith("https://"), samesite="lax", path="/",
        )
        return resp

    @router.get("/auth/vercel/callback")
    async def callback(request: Request, user: dict = Depends(current_user)) -> RedirectResponse:
        q = request.query_params
        next_path = "/connect"
        try:
            saved = signer.loads(request.cookies.get(STATE_COOKIE, ""), salt="vercel-state", max_age=STATE_MAX_AGE)
            next_path = saved["next"]
            if saved["user"] != user["email"]:
                return back(request, next_path, "expired")
            # Vercel passes our state back when the install started from our link; installs started on
            # Vercel's own page have none, and then the signed cookie alone ties it to this user.
            if q.get("state") and not secrets.compare_digest(saved["state"], q["state"]):
                return back(request, next_path, "expired")
        except BadSignature:
            if q.get("state"):
                return back(request, next_path, "expired")
        if not q.get("code"):
            return back(request, next_path, "denied")
        try:
            tok = await vercel.exchange(q["code"], f"{base(request)}/auth/vercel/callback")
        except (VercelError, httpx.HTTPError) as err:
            print(f"vercel connect failed: {err!r}")
            return back(request, next_path, "failed")
        db.save_vercel_account(
            user["email"], access_token=vercel._seal(tok["access_token"]), team_id=tok.get("team_id") or q.get("teamId"),
            vercel_user_id=tok.get("user_id"), configuration_id=tok.get("installation_id") or q.get("configurationId"),
            access_expires_at=vercel._expiry(tok),
        )
        try:
            db.update_vercel_account(user["email"], account=await vercel.account_name(user["email"]))
        except (httpx.HTTPError, NotConnected):
            pass
        # repos added before Vercel was connected get their Vercel project now
        for p, full in own_repos(db, user["email"]):
            try:
                await vercel.ensure_project(user["email"], p["slug"], full)
            except (VercelError, NotConnected, httpx.HTTPError) as err:
                print(f"vercel project for {p['slug']}: {err!r}")
                db.put_state(user["email"], p["slug"], "vercel", {"error": shown(err)})
        return back(request, next_path, "connected")

    @router.get("/api/vercel")
    def status(user: dict = Depends(current_user)) -> dict:
        acct = db.vercel_account(user["email"])
        linked = []
        for p, _ in own_repos(db, user["email"]):
            st = db.get_state(user["email"], p["slug"], "vercel") if acct else None
            if st:
                linked.append({"project": p["slug"], "title": p["title"], "vercel_project": st.get("name"), "error": st.get("error")})
        if not acct or not vercel.connected(user["email"]):
            return {"configured": vercel.configured, "connected": False}
        return {"configured": vercel.configured, "connected": True, "account": acct.get("account"),
                "team": bool(acct.get("team_id")), "since": acct["connected_at"], "projects": linked}

    @router.post("/api/vercel/disconnect")
    async def disconnect(user: dict = Depends(current_user)) -> dict:
        acct = db.vercel_account(user["email"])
        if acct and acct.get("configuration_id"):
            try:  # removes the integration from their Vercel account too
                await vercel.api(user["email"], "DELETE", f"/v1/integrations/configuration/{acct['configuration_id']}")
            except (httpx.HTTPError, NotConnected) as err:
                print(f"vercel uninstall failed: {err!r}")
        db.delete_vercel_account(user["email"])
        for p in db.projects(user["email"]):
            db.delete_state(user["email"], p["slug"], "vercel")
        return {"ok": True}

    return router
