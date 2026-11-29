"""Projects and their chats.

A chat is one change request: its own opencode session, its own folder (a git worktree)
and its own branch. opencode titles the session after the first reply; the title gives the
chat its shareable URL. Anyone signed in can open a chat by its link; only its owner can
write in it. Messages are read back from opencode, and live progress is relayed from
opencode's event stream, filtered to the chat's session.
"""

import asyncio
import json
import re
import secrets
import sys
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

import present
import report
import workspace as ws
from db import DB
from github import GitHub, NotConnected
from opencode_client import Opencode
from settings import Settings
from sites import BASE_BRANCH as SITE_BASE, NotConnected as SiteNotConnected, SiteError
from tools import INSTRUCTIONS, Tools, chat_slug

SLUG = re.compile(r"^[a-z0-9-]{1,64}$")
CHAT_ID = re.compile(r"^[0-9a-f]{8}$")
OUR_TOOLS = {
    "show_preview": "preview", "publish": "live", "merge": "merged",
    "setup_experiment": "experiment", "start_experiment": "experiment",
    "simulate_visitors": "visitors", "show_results": "results", "explain_results": "results", "ship_winner": "shipped", "send_report": "report",
}


class Prompt(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class Answer(BaseModel):
    answer: dict[str, str | list[str]]


class PermissionReply(BaseModel):
    decision: str = Field(pattern="^(once|always|reject)$")


def _tool_card(name: str, state: dict) -> dict | None:
    """Our own tools come back as cards (opencode names MCP tools <server>_<tool>), through present.card."""
    short = name.split("_", 1)[1] if name.startswith("laughing-engine_") else None
    if short not in OUR_TOOLS:
        return None
    out: dict = {}
    for part in state.get("content") or []:
        if part.get("type") == "text":
            try:
                parsed = json.loads(part["text"])
                out.update(parsed if isinstance(parsed, dict) else {})
            except ValueError:
                out["error"] = "unreadable"
    return present.card(OUR_TOOLS[short], state.get("status"), out)


def to_message(m: dict) -> dict | None:
    """opencode's message → what the chat shows: who, text, plain step labels, and our cards.

    Reasoning parts, tool inputs and opencode's tool names are never sent (see present.py)."""
    kind = m.get("type")
    if kind == "user":
        return {"id": m["id"], "who": "you", "text": m.get("text", "")}
    if kind != "assistant":
        return None
    text, tools, cards = [], [], []
    for part in m.get("content", []):
        if part.get("type") == "text" and part.get("text", "").strip():
            text.append(part["text"])
        elif part.get("type") == "tool":
            state = part.get("state") or {}
            card = _tool_card(part.get("name") or "", state)
            if card:
                cards.append(card)
            elif (part.get("name") or "") != "question":  # the question shows as its own card
                tools.append(present.step(part.get("name") or "", state.get("status")))
    if not text and not tools and not cards:
        return None
    out = {"id": m["id"], "who": "bot", "text": present.no_emoji("\n\n".join(text)), "tools": tools, "cards": cards}
    if m.get("error"):
        out["error"] = present.MESSAGE_FAILED
    return out


def upstream(err: Exception) -> HTTPException:
    if isinstance(err, ws.WorkspaceError):
        return HTTPException(502, str(err))
    return HTTPException(502, f"the agent is not reachable ({type(err).__name__}); is opencode running?")


class Chats:
    """Start a chat and send it messages. Shared by the web routes and the chat channels (WhatsApp)."""

    def __init__(self, settings: Settings, db: DB, oc: Opencode, gh: GitHub, model: str | None, mcp_url: str, mcp_key: str,
                 sites: list | None = None):
        self.settings, self.db, self.oc, self.gh = settings, db, oc, gh
        self.model, self.mcp_url, self.mcp_key = model, mcp_url, mcp_key
        self.sites = sites or []  # site connectors (sites.py): Shopify, WordPress
        self.clone_locks: dict[str, asyncio.Lock] = {}

    async def instruct(self, chat: dict) -> None:
        """Our rules for the agent, plus the Shopify notes for a store's theme. Sent with every message."""
        await self.oc.set_instructions(chat["session_id"], "laughing-engine", INSTRUCTIONS)
        project = self.db.project(chat["project"])
        site = project and self.site_for(project)
        if site:
            await self.oc.set_instructions(chat["session_id"], "site", site.NOTES)

    def site_for(self, project: dict):
        """The connector for a store or site project (Shopify, WordPress); None for a GitHub repo."""
        return next((s for s in self.sites if s.owns(project)), None)

    async def branch_from_base(self, p: dict, user_email: str, directory: Path, branch: str) -> None:
        """The chat's own folder and branch, from the latest live code: a GitHub clone, or a Shopify store's live theme."""
        base = Path(p["directory"])
        site = self.site_for(p)
        if site:  # a store or site: its live theme is the base
            try:
                async with self.clone_locks.setdefault(p["slug"], asyncio.Lock()):
                    await site.sync_base(p, user_email)
                    await ws.add_worktree(base, directory, branch, SITE_BASE)
            except SiteNotConnected:
                raise HTTPException(409, "Connect this site again on the Connections page")
            except (SiteError, httpx.HTTPError) as err:
                raise HTTPException(502, str(err))
            return
        env = await self.git_env(p, user_email)
        await self.ensure_clone(p, env)
        async with self.clone_locks.setdefault(p["slug"], asyncio.Lock()):
            default = await ws.refresh_base(base, env)
            await ws.add_worktree(base, directory, branch, f"origin/{default}")

    async def git_env(self, p: dict, user_email: str) -> dict | None:
        try:
            return await self.gh.git_env(user_email)
        except NotConnected:
            if p["created_by"] == "seed":
                return None  # public seed repo: reading works without a token
            raise HTTPException(409, "Connect GitHub again to work on this project")

    async def ensure_clone(self, p: dict, env: dict | None) -> None:
        directory = Path(p["directory"])
        async with self.clone_locks.setdefault(p["slug"], asyncio.Lock()):
            if not (directory / ".git").exists():
                directory.parent.mkdir(parents=True, exist_ok=True)
                await ws.run(["git", "clone", "--quiet", p["repo_url"], str(directory)], env=env)

    async def wire_agent(self, chat: dict) -> None:
        """Give the chat's folder our tools. opencode keeps these in memory, so do it before every prompt."""
        await self.oc.register_mcp(chat["directory"], "laughing-engine", self.mcp_url, {"x-le-key": self.mcp_key, "x-le-chat": chat["id"]})

    async def start(self, p: dict, user_email: str, text: str) -> dict:
        """Start a change: fresh folder and branch from the latest code, a session there, then the first message."""
        chat_id = secrets.token_hex(4)
        directory = self.settings.workspaces_dir / "chats" / p["slug"] / chat_id
        try:
            await self.branch_from_base(p, user_email, directory, f"le/{chat_id}")
            session_id = await self.oc.create_session(str(directory), self.model)
            chat = {"id": chat_id, "project": p["slug"], "user_email": user_email, "session_id": session_id,
                    "title": text.strip().splitlines()[0][:60], "branch": f"le/{chat_id}", "directory": str(directory)}
            self.db.add_chat(**chat)
            await self.wire_agent(chat)
            await self.instruct(chat)
            await self.oc.prompt(session_id, text)
        except (httpx.HTTPError, ws.WorkspaceError) as err:
            raise upstream(err)
        return self.db.chat(chat_id)

    async def say(self, chat: dict, text: str) -> None:
        try:
            await self.wire_agent(chat)
            await self.instruct(chat)  # keep older chats current
            await self.oc.prompt(chat["session_id"], text)
        except httpx.HTTPError as err:
            raise upstream(err)
        self.db.update_chat(chat["id"])  # bump updated_at so the chat rises in the sidebar


def build_router(settings: Settings, db: DB, oc: Opencode, tools: Tools, current_user, chats: Chats,
                 bus=None, experiments=None) -> APIRouter:
    router = APIRouter(prefix="/api")

    # ------------------------------------------------------------ helpers

    def viewer(request: Request) -> dict | None:
        """Whoever is looking: the signed-in person, or None. Projects, chats and results are public to read
        (a link is enough, and it never expires); only a chat's owner can write in it."""
        try:
            return current_user(request)
        except HTTPException:
            return None

    def public_project_or_404(slug: str) -> dict:
        p = db.project(slug) if SLUG.match(slug) else None
        if not p:
            raise HTTPException(404, "no such project")
        return p

    def owns(p: dict, user: dict | None) -> bool:
        return bool(user) and p["created_by"] in ("seed", user["email"])

    def chats_shown(p: dict, user: dict | None) -> list[dict]:
        """The person's own chats in a project they work in; everyone's for a visitor."""
        return db.chats(p["slug"], user["email"]) if owns(p, user) else db.project_chats(p["slug"])

    def project_or_404(slug: str, user: dict) -> dict:
        if not SLUG.match(slug):
            raise HTTPException(400, "bad project")
        p = db.project(slug)
        # seeded projects are everyone's; a connected repo belongs to the person who added it
        if not p or p["created_by"] not in ("seed", user["email"]):
            raise HTTPException(404, "no such project")
        return p

    def chat_or_404(chat_id: str) -> dict:
        chat = db.chat(chat_id) if CHAT_ID.match(chat_id) else None
        if not chat:
            raise HTTPException(404, "no such chat")
        return chat

    def owner_only(chat: dict, user: dict) -> None:
        if chat["user_email"] != user["email"]:
            raise HTTPException(403, "Only the person who started this chat can write in it")

    async def sync_title(chat: dict) -> dict:
        info = await oc.session(chat["session_id"])
        title = (info or {}).get("title")
        if title and not title.lower().startswith("new session") and title != chat.get("title"):
            db.update_chat(chat["id"], title=title)
            chat = {**chat, "title": title}
        return chat

    def chat_card(chat: dict, project: dict, user: dict | None) -> dict:
        return {
            "id": chat["id"], "slug": chat_slug(chat), "title": chat.get("title") or "New change",
            "project": project["slug"], "project_title": project["title"], "status": chat["status"],
            "live_url": chat.get("live_url"),
            # a visitor without an account doesn't get the owner's email
            "owner": chat["user_email"] if user else None, "can_write": bool(user) and chat["user_email"] == user["email"],
            "updated_at": chat["updated_at"],
        }

    # ------------------------------------------------------------ projects

    @router.get("/projects")
    def projects(user: dict = Depends(current_user)) -> list[dict]:
        out = []
        for p in db.projects(user["email"]):
            out.append({
                "slug": p["slug"], "title": p["title"], "repo": p["repo_url"], "private": bool(p["private"]),
                "flagsmith_url": experiments.project_dashboard_url(p["slug"]) if experiments else None,
                "chats": [{"id": c["id"], "slug": chat_slug(c), "title": c.get("title") or "New change",
                           "status": c["status"], "updated_at": c["updated_at"]} for c in db.chats(p["slug"], user["email"])],
            })
        return out

    def test_row(c: dict) -> dict | None:
        """One chat's test as the results pages show it: its last saved numbers (the watcher keeps them fresh)."""
        card = present.experiment(experiments.experiment_card(c["id"])) if experiments else None
        if not card:
            return None
        return {**card, "chat_id": c["id"], "chat_slug": chat_slug(c), "title": c.get("title") or "New change",
                "live_url": c.get("live_url"), "started_at": c["created_at"]}

    @router.get("/projects/{slug}")
    def project(slug: str, user: dict | None = Depends(viewer)) -> dict:
        """A project as a shared link shows it: its chats and whether the viewer can start one."""
        p = public_project_or_404(slug)
        return {"slug": p["slug"], "title": p["title"], "repo": p["repo_url"], "can_write": owns(p, user),
                "signed_in": bool(user), "flagsmith_url": experiments.project_dashboard_url(p["slug"]) if experiments else None,
                "chats": [{"id": c["id"], "slug": chat_slug(c), "title": c.get("title") or "New change",
                           "status": c["status"], "updated_at": c["updated_at"]} for c in chats_shown(p, user)]}

    @router.get("/projects/{slug}/results")
    def results(slug: str, user: dict | None = Depends(viewer)) -> dict:
        """Every test in this project, newest first, with its last saved numbers (the watcher keeps them fresh)."""
        p = public_project_or_404(slug)
        tests = [t for t in (test_row(c) for c in chats_shown(p, user)) if t]
        has_data = any(((t["results"] or {}).get("now") or {}).get("visitors") for t in tests)
        return {"project": {"slug": p["slug"], "title": p["title"]}, "tests": tests, "has_data": has_data}

    @router.post("/projects/{slug}/chats", status_code=201)
    async def new_chat(slug: str, body: Prompt, user: dict = Depends(current_user)) -> dict:
        """Start a change: fresh folder and branch from the latest code, a session there, then the first message."""
        chat = await chats.start(project_or_404(slug, user), user["email"], body.text)
        return {"id": chat["id"], "slug": chat_slug(chat)}

    # ------------------------------------------------------------ one chat

    @router.get("/chats/{chat_id}")
    async def read_chat(chat_id: str, user: dict | None = Depends(viewer)) -> dict:
        chat = chat_or_404(chat_id)
        project = db.project(chat["project"])
        try:
            chat = await sync_title(chat)
            raw = await oc.messages(chat["session_id"])
            perms = await oc.permission_requests(chat["session_id"])
            forms = await oc.forms(chat["session_id"])
        except httpx.HTTPError as err:
            raise upstream(err)
        last = next((m for m in reversed(raw) if m.get("type") in ("user", "idle")), None)
        messages = [x for x in (to_message(m) for m in raw) if x]
        present.check_numbers(messages)  # replies about results may only quote numbers the results contain
        return {
            "chat": chat_card(chat, project, user),
            "messages": messages,
            "permissions": [present.permission(r) for r in perms],
            # the agent asking the person something, with choices (opencode's question tool)
            "questions": [{"id": f["id"], "fields": [{
                "key": q["key"], "title": q.get("title"), "description": q.get("description"),
                "options": [{"value": o["value"], "label": o.get("label") or o["value"], "description": o.get("description")} for o in q.get("options") or []],
                "custom": bool(q.get("custom")), "multiple": q.get("type") in ("multiselect", "array"),  # opencode: multiple=true → "multiselect"
            } for q in f.get("fields", [])]} for f in forms],
            # this chat's test as last saved (the watcher keeps it fresh and says so over the stream)
            "experiment": present.experiment(experiments.experiment_card(chat_id)) if experiments else None,
            # what Twig is doing in the background, live: the Flagsmith test and the live link's build
            "activity": {"flagsmith": experiments.status(chat_id) if experiments else None, "build": tools.build_status(chat_id)},
            # working = the last user turn has no idle marker after it
            "busy": bool(last and last.get("type") == "user"),
        }

    @router.post("/chats/{chat_id}/messages", status_code=202)
    async def send(chat_id: str, body: Prompt, user: dict = Depends(current_user)) -> dict:
        chat = chat_or_404(chat_id)
        owner_only(chat, user)
        await chats.say(chat, body.text)
        return {"ok": True}

    @router.post("/chats/{chat_id}/stop")
    async def stop(chat_id: str, user: dict = Depends(current_user)) -> dict:
        chat = chat_or_404(chat_id)
        owner_only(chat, user)
        await oc.interrupt(chat["session_id"])
        return {"ok": True}

    @router.post("/chats/{chat_id}/permission/{request_id}")
    async def permission(chat_id: str, request_id: str, body: PermissionReply, user: dict = Depends(current_user)) -> dict:
        chat = chat_or_404(chat_id)
        owner_only(chat, user)
        await oc.reply_permission(chat["session_id"], request_id, body.decision)
        return {"ok": True}

    @router.post("/chats/{chat_id}/answer/{form_id}")
    async def answer(chat_id: str, form_id: str, body: Answer, user: dict = Depends(current_user)) -> dict:
        chat = chat_or_404(chat_id)
        owner_only(chat, user)
        try:
            await chats.wire_agent(chat)  # the agent may call our tools right after the answer
            await oc.reply_form(chat["session_id"], form_id, body.answer)
        except httpx.HTTPError as err:
            raise upstream(err)
        return {"ok": True}

    @router.get("/chats/{chat_id}/shots/{name}")
    def shot(chat_id: str, name: str, user: dict | None = Depends(viewer)) -> FileResponse:
        path = tools.shot_file(chat_or_404(chat_id)["id"], name)
        if not path:
            raise HTTPException(404, "no such screenshot")
        return FileResponse(path, media_type="image/png", headers={"cache-control": "public, max-age=31536000, immutable"})

    @router.get("/chats/{chat_id}/report.pdf")
    async def report_pdf(chat_id: str, user: dict | None = Depends(viewer)) -> FileResponse:
        """The test's results as a PDF, built from the same numbers the person sees."""
        chat = chat_or_404(chat_id)
        shown = present.experiment(experiments.experiment_card(chat_id)) if experiments else None
        if not shown:
            raise HTTPException(404, "This chat has no test yet")
        project = db.project(chat["project"])
        folder = settings.data_dir / "reports"
        folder.mkdir(parents=True, exist_ok=True)
        page, out = folder / f"{chat_id}.html", folder / f"{chat_id}.pdf"
        page.write_text(report.build_html(chat.get("title") or "Test", project["title"], shown), encoding="utf-8")
        try:
            await ws.run([sys.executable, str(Path(report.__file__)), str(page), str(out)], timeout=120)
        except ws.WorkspaceError as err:
            print(f"report for {chat_id} failed: {err!r}")
            raise HTTPException(502, "The report couldn't be made right now. Try again in a minute.")
        name = re.sub(r"[^a-z0-9-]+", "-", (chat.get("title") or "test").lower()).strip("-")[:60] or "test"
        return FileResponse(out, media_type="application/pdf", filename=f"{name}-results.pdf",
                            headers={"cache-control": "no-store"})

    @router.get("/chats/{chat_id}/dashboard")
    def dashboard(chat_id: str, user: dict | None = Depends(viewer)) -> dict:
        """One chat's test, live from Flagsmith: public and read-only, like every shared link."""
        chat = chat_or_404(chat_id)
        p = db.project(chat["project"])
        flagsmith = experiments.status(chat_id) if experiments else None
        exp = db.experiment(chat_id) or {}
        return {"project": {"slug": p["slug"], "title": p["title"]}, "test": test_row(chat),
                "flagsmith": flagsmith, "checked_at": (exp.get("results") or {}).get("checked_at"),
                "flagsmith_url": (flagsmith or {}).get("dashboard_url")}

    @router.get("/chats/{chat_id}/live")
    async def live(chat_id: str, user: dict | None = Depends(viewer)) -> dict:
        chat_or_404(chat_id)
        return await tools.live(chat_id)

    @router.get("/chats/{chat_id}/events")
    async def events(chat_id: str, user: dict | None = Depends(viewer)) -> StreamingResponse:
        chat = chat_or_404(chat_id)
        sid = chat["session_id"]

        async def stream():
            # one queue, fed by opencode's events (filtered to this session) and by our own (the bus)
            out: asyncio.Queue = asyncio.Queue(maxsize=500)
            ours = bus.subscribe(chat_id) if bus else None

            async def from_opencode():
                async for ev in oc.events():
                    data = ev.get("data") or {}
                    if data.get("sessionID") != sid:
                        continue
                    kind = ev.get("type")
                    if kind in ("session.reasoning.delta", "session.tool.input.delta"):
                        continue
                    if kind == "session.text.delta":
                        await out.put({"type": "delta", "message": data.get("assistantMessageID"), "text": present.no_emoji(data.get("delta", ""), chunk=True)})
                    else:
                        await out.put({"type": kind})

            async def from_bus():
                while True:
                    await out.put(await ours.get())

            pumps = [asyncio.create_task(from_opencode())] + ([asyncio.create_task(from_bus())] if ours else [])
            try:
                yield ": connected\n\n"
                while True:
                    try:
                        payload = await asyncio.wait_for(out.get(), timeout=25)
                        yield f"data: {json.dumps(payload)}\n\n"
                    except asyncio.TimeoutError:
                        if all(p.done() for p in pumps):
                            return
                        yield ": keep-alive\n\n"
            except (httpx.HTTPError, asyncio.CancelledError):
                return
            finally:
                for p in pumps:
                    p.cancel()
                if ours:
                    bus.unsubscribe(chat_id, ours)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"cache-control": "no-cache", "x-accel-buffering": "no"})

    return router
