"""Projects and the project chat: each signed-in user has one opencode session per project,
working in that project's clone. Messages are read from opencode; live progress is relayed
from opencode's event stream, filtered to the user's session."""

import asyncio
import json
import re
import subprocess
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from db import DB
from github import GitHub, NotConnected
from opencode_client import Opencode

STATE_KEYS = {"run"}  # what the UI may store per project; grows with the flow (preview, experiment…)
SLUG = re.compile(r"^[a-z0-9-]{1,64}$")


class Prompt(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class PermissionReply(BaseModel):
    decision: str = Field(pattern="^(once|always|reject)$")


class StatePut(BaseModel):
    data: object = None


def to_message(m: dict) -> dict | None:
    """opencode's message → what the chat shows: who, text, and the tools used."""
    kind = m.get("type")
    if kind == "user":
        return {"id": m["id"], "who": "you", "text": m.get("text", "")}
    if kind != "assistant":
        return None
    text, tools = [], []
    for part in m.get("content", []):
        if part.get("type") == "text" and part.get("text", "").strip():
            text.append(part["text"])
        elif part.get("type") == "tool":
            state = part.get("state") or {}
            tools.append({"name": part.get("name"), "status": state.get("status"), "target": _target(state.get("input") or {})})
    if not text and not tools:
        return None
    out = {"id": m["id"], "who": "bot", "text": "\n\n".join(text), "tools": tools}
    if m.get("error"):
        out["error"] = str(m["error"])[:500]
    return out


def _target(inp: dict) -> str | None:
    for key in ("path", "filePath", "command", "pattern", "url"):
        if isinstance(inp.get(key), str):
            return inp[key]
    return None


def build_router(db: DB, oc: Opencode, gh: GitHub, current_user, model: str | None) -> APIRouter:
    router = APIRouter(prefix="/api/projects")
    clone_locks: dict[str, asyncio.Lock] = {}

    def project_or_404(slug: str, user: dict) -> dict:
        if not SLUG.match(slug):
            raise HTTPException(400, "bad project")
        p = db.project(slug)
        # seeded projects are everyone's; a connected repo belongs to the person who added it
        if not p or p["created_by"] not in ("seed", user["email"]):
            raise HTTPException(404, "no such project")
        return p

    async def ensure_clone(p: dict, user: dict) -> None:
        directory = Path(p["directory"])
        if (directory / ".git").exists():
            return
        async with clone_locks.setdefault(p["slug"], asyncio.Lock()):
            if (directory / ".git").exists():
                return
            directory.parent.mkdir(parents=True, exist_ok=True)
            env = None
            if p["created_by"] != "seed":  # the user's own repo, possibly private: clone as them
                try:
                    env = await gh.git_env(user["email"])
                except NotConnected:
                    raise HTTPException(409, "Connect GitHub again to open this project")
            # A thread, not asyncio subprocesses: uvicorn --reload on Windows runs a loop that has none.
            proc = await asyncio.to_thread(
                subprocess.run, ["git", "clone", "--quiet", p["repo_url"], str(directory)],
                capture_output=True, text=True, timeout=300, env=env,
            )
            if proc.returncode != 0:
                raise HTTPException(502, f"could not clone {p['repo_url']}: {proc.stderr[:300]}")

    async def session_for(user: dict, p: dict, create: bool) -> str | None:
        sid = db.session_of(user["email"], p["slug"])
        if sid and await oc.session_exists(sid):
            return sid
        if not create:
            return None
        await ensure_clone(p, user)
        sid = await oc.create_session(p["directory"], model)
        db.set_session(user["email"], p["slug"], sid)
        return sid

    def upstream_error(err: httpx.HTTPError) -> HTTPException:
        return HTTPException(502, f"the agent is not reachable ({type(err).__name__}); is opencode running?")

    @router.get("")
    def projects(user: dict = Depends(current_user)) -> list[dict]:
        return [{"slug": p["slug"], "title": p["title"], "repo": p["repo_url"], "private": bool(p["private"])}
                for p in db.projects(user["email"])]

    @router.get("/{slug}/chat")
    async def history(slug: str, user: dict = Depends(current_user)) -> dict:
        p = project_or_404(slug, user)
        try:
            sid = await session_for(user, p, create=False)
            if not sid:
                return {"messages": [], "permissions": [], "busy": False}
            raw = await oc.messages(sid)
            perms = await oc.permission_requests(sid)
        except httpx.HTTPError as err:
            raise upstream_error(err)
        last = next((m for m in reversed(raw) if m.get("type") in ("user", "idle")), None)
        return {
            "messages": [x for x in (to_message(m) for m in raw) if x],
            "permissions": [{"id": r["id"], "action": r.get("action"), "resources": r.get("resources", []), "message": r.get("message")} for r in perms],
            # the session is working when the last user turn has no idle marker after it
            "busy": bool(last and last.get("type") == "user"),
        }

    @router.post("/{slug}/chat", status_code=202)
    async def send(slug: str, body: Prompt, user: dict = Depends(current_user)) -> dict:
        p = project_or_404(slug, user)
        try:
            sid = await session_for(user, p, create=True)
            await oc.prompt(sid, body.text)
        except httpx.HTTPError as err:
            raise upstream_error(err)
        return {"ok": True}

    @router.post("/{slug}/chat/stop")
    async def stop(slug: str, user: dict = Depends(current_user)) -> dict:
        p = project_or_404(slug, user)
        sid = await session_for(user, p, create=False)
        if sid:
            await oc.interrupt(sid)
        return {"ok": True}

    @router.post("/{slug}/chat/new")
    async def new_chat(slug: str, user: dict = Depends(current_user)) -> dict:
        p = project_or_404(slug, user)
        await ensure_clone(p, user)
        db.set_session(user["email"], slug, await oc.create_session(p["directory"], model))
        return {"ok": True}

    @router.post("/{slug}/chat/permission/{request_id}")
    async def permission(slug: str, request_id: str, body: PermissionReply, user: dict = Depends(current_user)) -> dict:
        p = project_or_404(slug, user)
        sid = await session_for(user, p, create=False)
        if not sid:
            raise HTTPException(404, "no chat")
        await oc.reply_permission(sid, request_id, body.decision)
        return {"ok": True}

    @router.get("/{slug}/chat/events")
    async def events(slug: str, user: dict = Depends(current_user)) -> StreamingResponse:
        p = project_or_404(slug, user)
        sid = await session_for(user, p, create=False)

        async def stream():
            yield ": connected\n\n"
            try:
                async for ev in oc.events():
                    data = ev.get("data") or {}
                    # follow whichever session is this user's chat right now (it changes on "new chat")
                    current = db.session_of(user["email"], slug) or sid
                    if data.get("sessionID") != current:
                        continue
                    if ev.get("type") in ("session.text.delta", "session.reasoning.delta", "session.tool.input.delta"):
                        if ev["type"] != "session.text.delta":
                            continue
                        payload = {"type": "delta", "message": data.get("assistantMessageID"), "text": data.get("delta", "")}
                    else:
                        payload = {"type": ev.get("type")}
                    yield f"data: {json.dumps(payload)}\n\n"
            except (httpx.HTTPError, asyncio.CancelledError):
                return

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"cache-control": "no-cache", "x-accel-buffering": "no"})

    @router.get("/{slug}/state/{key}")
    def get_state(slug: str, key: str, user: dict = Depends(current_user)) -> dict:
        project_or_404(slug, user)
        if key not in STATE_KEYS:
            raise HTTPException(400, "bad state key")
        return {"data": db.get_state(user["email"], slug, key)}

    @router.put("/{slug}/state/{key}")
    def put_state(slug: str, key: str, body: StatePut, user: dict = Depends(current_user)) -> dict:
        project_or_404(slug, user)
        if key not in STATE_KEYS:
            raise HTTPException(400, "bad state key")
        db.put_state(user["email"], slug, key, body.data)
        return {"ok": True}

    return router
