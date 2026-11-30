"""Flagsmith's own dashboard, read-only, for anyone with a link.

The dashboard is Flagsmith's open-source web app (its built files, copied out of the official
flagsmith/flagsmith-frontend image when the server is built; nothing of theirs is in our repo).
It runs in the visitor's browser and calls /api/v1/..., which lands here: the gate. The gate
adds the team's Flagsmith key on the server, so no key or login ever reaches a browser, and it
only lets reading through (GET), never anything that changes Flagsmith, and nothing that shows
secrets (server-side keys, webhooks, people's emails, invites).

The dashboard thinks it's signed in because it runs in "cookie sign-in" mode with the cookie
`t` set; "who am I" is answered here with a read-only viewer, since a key isn't a person.
"""

import os
import re
from pathlib import Path

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

FLAGSMITH = "https://api.flagsmith.com"
VERSION = "2.295.2"  # the dashboard build deploy/Dockerfile copies; keep the two in step
# the server's build puts it at /app/flagsmith-dashboard (deploy/Dockerfile); on a laptop, in data/ (git-ignored)
DIR = next((d for d in (Path(os.environ.get("FLAGSMITH_DASHBOARD_DIR", "/app/flagsmith-dashboard")),
                        Path(__file__).parent / "data" / "flagsmith-dashboard") if d.exists()), Path("/app/flagsmith-dashboard"))

# what the dashboard may not read, even though the team's key could: secrets and people
BLOCKED = re.compile(r"(^|/)(api-keys|master-api-keys|webhooks|invites|invite-links|users|groups|user-permissions|"
                     r"user-group-permissions|integrations|subscription|chargebee|usage-data|sso|saml|oauth|"
                     r"github|slack|mfa|auth)(/|\.|$)")  # "." too: a format suffix like api-keys.json
VIEWER = {"id": 0, "uuid": "00000000-0000-0000-0000-000000000000", "email": "viewer@twig", "first_name": "Twig",
          "last_name": "viewer", "is_superuser": False, "is_staff": False, "date_joined": None,
          "auth_type": "EMAIL", "is_active": True, "sign_up_type": None, "onboarding": None}

# the only things a visitor may ask Flagsmith to do: recalculate a test's numbers (it changes nothing)
RECOMPUTE = re.compile(r"environments/[\w-]+/experiments/\d+/(results|exposures)/refresh")

# what the dashboard asks about the signed-in person, answered for the read-only viewer
FAKE = {"auth/users/me": VIEWER, "auth/mfa/user-active-methods": [], "auth/logout": {}}

OVERRIDES = """window.projectOverrides = {
    api: '/api/v1/',
    apiProxyEnabled: true,
    cookieAuthEnabled: 'true',
    preventSignup: true,
    preventEmailPassword: false,
    preventForgotPassword: true,
    disableAnalytics: true,
    flagsmithAnalytics: false,
    flagsmithRealtime: false,
    hideInviteLinks: true,
    useSecureCookies: true,
    maintenance: false,
};"""


def page() -> str:
    """The dashboard's one HTML page (a template in their build; we only drop its optional blocks)."""
    html = (DIR / "static" / "index.handlebars").read_text(encoding="utf-8")
    return re.sub(r"\{\{#if \w+\}\}.*?\{\{/if\}\}", "", html, flags=re.S)


def build_router(api_key: str, http: httpx.AsyncClient | None = None) -> APIRouter:
    router = APIRouter()
    client = http or httpx.AsyncClient(base_url=FLAGSMITH, timeout=30)

    def ready() -> bool:
        return bool(api_key) and (DIR / "static" / "index.handlebars").exists()

    def html_page() -> Response:
        if not ready():
            return HTMLResponse("<p>The Flagsmith dashboard isn't set up on this server.</p>", status_code=503)
        resp = HTMLResponse(page(), headers={"cache-control": "no-store"})
        # "signed in" for the dashboard; the real access is the server's key, behind the gate
        resp.set_cookie("t", "true", path="/", secure=True, samesite="lax")
        return resp

    @router.get("/project/{rest:path}")
    @router.get("/organisation/{rest:path}")
    def dashboard(rest: str = "") -> Response:
        return html_page()

    @router.get("/config/project-overrides")
    def overrides() -> Response:
        return Response(OVERRIDES, media_type="application/javascript", headers={"cache-control": "no-store"})

    @router.get("/static/{name:path}")
    def static(name: str) -> Response:
        path = (DIR / "static" / name).resolve()
        if not ready() or not path.is_file() or (DIR / "static").resolve() not in path.parents or path.suffix in (".map", ".handlebars"):
            return Response(status_code=404)
        return FileResponse(path, headers={"cache-control": "public, max-age=31536000, immutable"})

    @router.get("/version")
    def version() -> dict:
        """The dashboard's own version (it compares it with Flagsmith's)."""
        return {"ci_commit_sha": "", "image_tag": VERSION, "package_versions": {".": VERSION}}

    @router.get("/_backend_version")
    async def backend_version() -> Response:
        r = await client.get("/version/")
        return JSONResponse(r.json() if r.status_code == 200 else {}, status_code=r.status_code)

    @router.api_route("/api/v1/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
    async def gate(path: str, request: Request) -> Response:
        if not api_key:
            return JSONResponse({"detail": "Flagsmith isn't set up on this server"}, status_code=503)
        clean = path.strip("/")
        if re.search(r"[%?#;]", clean) or ".." in clean:
            # still encoded after our decode: Flagsmith decodes again, so "api%252Dkeys" would slip past BLOCKED;
            # "?" and "#" would cut the path short on the way out, ";" and ".." change what Django routes
            return JSONResponse({"detail": "Not found."}, status_code=404)
        if clean in FAKE and request.method in ("GET", "POST"):  # questions about "the person" a key can't answer
            return JSONResponse(FAKE[clean])
        if clean.endswith("/my-permissions") and request.method == "GET":
            # sees everything so every screen shows; changing anything is still refused below
            return JSONResponse({"admin": True, "permissions": [], "is_directly_granted": True, "derived_from": {"groups": [], "roles": []}})
        recompute = request.method == "POST" and RECOMPUTE.fullmatch(clean)
        if request.method != "GET" and not recompute:
            return JSONResponse({"detail": "This dashboard is read-only."}, status_code=403)
        hidden = BLOCKED.search(clean)
        if hidden:
            # an empty list, not an error: the dashboard stops loading when these fail
            plain = hidden.group(2) in ("users", "invites", "invite-links", "api-keys", "master-api-keys", "webhooks")
            return JSONResponse([] if plain else {"count": 0, "next": None, "previous": None, "results": []})
        r = await client.request(request.method, f"/api/v1/{path}", params=list(request.query_params.multi_items()),
                                 headers={"authorization": f"Api-Key {api_key}", "accept": "application/json"})
        body = r.content.replace(f"{FLAGSMITH}/api/v1/".encode(), b"/api/v1/")  # paging links stay on the gate
        return Response(body, status_code=r.status_code, media_type=r.headers.get("content-type", "application/json"),
                        headers={"cache-control": "no-store"})

    return router


def experiment_url(project_id: int, environment_key: str, experiment_id: int | None) -> str:
    """Where a chat's test is on the shared dashboard (its experiment, or the list before there is one)."""
    base = f"/project/{project_id}/environment/{environment_key}/experiments"
    return f"{base}/{experiment_id}" if experiment_id else base
