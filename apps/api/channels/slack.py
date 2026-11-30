"""Slack adapter: "Add to Slack" installs the bot and links the person in one step; their DMs with
the app come in through the Events API, button taps through interactivity; replies go out as the bot.

- Install: OAuth v2. The reply carries the workspace's bot token (stored encrypted, one per
  workspace) and the installing person's Slack id, so (slack, "<team>:<user>") is linked to the
  signed-in Twigs user straight away. No code to type.
- In: POST /api/webhooks/slack (message.im) and /api/webhooks/slack/actions (block_actions), both
  signed by Slack (v0 HMAC of "v0:<timestamp>:<body>" with the signing secret).
- Out: chat.postMessage to the person's user id (Slack posts it in their DM with the app), Block Kit
  buttons and selects, files.getUploadURLExternal + completeUploadExternal for screenshots.
"""

import hashlib
import hmac
import json
import logging
import secrets
import time
from urllib.parse import parse_qs, quote, urlencode

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer

import channels
from channels import Message
from db import DB
from settings import Settings

log = logging.getLogger(__name__)
API = "https://slack.com/api"
SCOPES = "chat:write,im:history,im:write,files:write"
STATE_COOKIE = "le_slack_state"
STATE_MAX_AGE = 600
MAX_SKEW = 300  # Slack's advice: refuse requests more than 5 minutes old (replays)
# shortcut: in-memory dedupe of Slack's retries, lost on restart and not shared across workers (same as WhatsApp's)
_seen: set[str] = set()
_dms: dict[str, str] = {}  # "<team>:<user>" -> DM channel id, for file uploads
_store: dict = {}  # db and fernet, set by build_router so the outbox can find a workspace's token


def valid_signature(body: bytes, timestamp: str, given: str, secret: str, now: float | None = None) -> bool:
    try:
        fresh = abs((now or time.time()) - int(timestamp)) <= MAX_SKEW
    except ValueError:
        return False
    digest = "v0=" + hmac.new(secret.encode(), f"v0:{timestamp}:".encode() + body, hashlib.sha256).hexdigest()
    return bool(secret and given) and fresh and hmac.compare_digest(digest, given)


def parse_event(payload: dict) -> Message | None:
    """A person's message in their DM with the app; None for anything else (our own posts, edits, joins)."""
    ev = payload.get("event") or {}
    if (ev.get("type") != "message" or ev.get("channel_type") != "im" or ev.get("bot_id") or ev.get("subtype")
            or not ev.get("user") or not payload.get("team_id")):
        return None
    if ev.get("channel"):
        _dms[f"{payload['team_id']}:{ev['user']}"] = ev["channel"]
    return Message("slack", f"{payload['team_id']}:{ev['user']}", ev.get("text", ""), None, payload.get("event_id", ""))


def parse_action(payload: dict) -> Message | None:
    """A tap on one of our buttons or a pick from our select, as the same Message a typed reply is."""
    if payload.get("type") != "block_actions" or not payload.get("actions"):
        return None
    act = payload["actions"][0]
    picked = act.get("selected_option") or {}
    value = act.get("value") or picked.get("value")
    label = ((act.get("text") or picked.get("text") or {}).get("text")) or ""
    team, user = (payload.get("team") or {}).get("id"), (payload.get("user") or {}).get("id")
    if not (value and team and user):
        return None
    return Message("slack", f"{team}:{user}", label, value, act.get("action_ts", ""))


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_router(settings: Settings, db: DB, current_user, conversation) -> APIRouter:
    router = APIRouter()
    signer = URLSafeTimedSerializer(settings.session_secret)
    _store.update(db=db, fernet=Fernet(settings.token_encryption_key.encode()) if settings.token_encryption_key else None)
    configured = bool(settings.slack_client_id and settings.slack_client_secret and settings.slack_signing_secret
                      and _store["fernet"])

    def base(request: Request) -> str:
        return settings.base_for(request.headers.get("x-forwarded-host") or request.headers.get("host"))

    def back(request: Request, result: str, destination: str | None = None) -> RedirectResponse:
        resp = RedirectResponse(destination or f"{base(request)}/connect?slack={result}", status_code=302)
        resp.delete_cookie(STATE_COOKIE, path="/")
        return resp

    async def signed_body(request: Request) -> bytes:
        body = await request.body()
        if not valid_signature(body, request.headers.get("x-slack-request-timestamp", ""),
                               request.headers.get("x-slack-signature", ""), settings.slack_signing_secret):
            raise HTTPException(401)
        return body

    def queue(msg: Message | None, tasks: BackgroundTasks) -> None:
        if msg and msg.id not in _seen:
            _seen.add(msg.id)
            tasks.add_task(conversation.handle, msg)

    @router.post("/api/webhooks/slack")
    async def events(request: Request, tasks: BackgroundTasks):
        payload = json.loads(await signed_body(request))
        if payload.get("type") == "url_verification":  # Slack checking the URL when the app is set up
            return {"challenge": payload.get("challenge", "")}
        queue(parse_event(payload), tasks)
        return {"ok": True}  # answer within 3 s; Slack retries anything slow

    @router.post("/api/webhooks/slack/actions")
    async def actions(request: Request, tasks: BackgroundTasks):
        form = parse_qs((await signed_body(request)).decode())  # payload=<JSON>, form-encoded
        try:
            payload = json.loads((form.get("payload") or ["{}"])[0])
        except ValueError:
            raise HTTPException(400)
        queue(parse_action(payload), tasks)
        return {"ok": True}

    @router.get("/api/slack")
    def status(user: dict = Depends(current_user)) -> dict:
        link = db.chat_link("slack", user["email"])
        team = db.slack_team(link["handle"].split(":", 1)[0]) if link else None
        return {"configured": configured, "connected": bool(link),
                "team": team["team_name"] if team else None, "since": link["linked_at"] if link else None}

    @router.get("/auth/slack")
    def install(request: Request) -> RedirectResponse:
        """Add to Slack. Signed out? Sign in to Twigs first, then come back here."""
        try:
            user = current_user(request)
        except HTTPException:
            return RedirectResponse(f"{base(request)}/auth/google?next={quote('/auth/slack', safe='')}", status_code=302)
        if not configured:
            return back(request, "unconfigured")
        state = secrets.token_urlsafe(24)
        query = urlencode({"client_id": settings.slack_client_id, "scope": SCOPES,
                           "redirect_uri": f"{base(request)}/auth/slack/callback", "state": state})
        resp = RedirectResponse(f"https://slack.com/oauth/v2/authorize?{query}", status_code=302)
        resp.set_cookie(STATE_COOKIE, signer.dumps({"state": state, "user": user["email"]}, salt="slack-state"),
                        max_age=STATE_MAX_AGE, httponly=True, secure=base(request).startswith("https://"),
                        samesite="lax", path="/")
        return resp

    @router.get("/auth/slack/callback")
    async def callback(request: Request, code: str = "", state: str = "", error: str = "",
                       user: dict = Depends(current_user)) -> RedirectResponse:
        try:
            saved = signer.loads(request.cookies.get(STATE_COOKIE, ""), salt="slack-state", max_age=STATE_MAX_AGE)
        except BadSignature:
            return back(request, "expired")
        if saved["user"] != user["email"] or not secrets.compare_digest(saved["state"], state):
            return back(request, "expired")
        if error or not code:
            return back(request, "denied")
        r = await channels.http.post(f"{API}/oauth.v2.access", data={
            "code": code, "client_id": settings.slack_client_id, "client_secret": settings.slack_client_secret,
            "redirect_uri": f"{base(request)}/auth/slack/callback"})
        tok = r.json() if r.is_success else {}
        team, person = (tok.get("team") or {}).get("id"), (tok.get("authed_user") or {}).get("id")
        if not (tok.get("ok") and tok.get("access_token") and team and person):
            log.error("slack install failed: %s", str(tok.get("error") or r.status_code))
            return back(request, "failed")
        db.save_slack_team(team, team_name=(tok.get("team") or {}).get("name"), bot_user_id=tok.get("bot_user_id"),
                           bot_token=_store["fernet"].encrypt(tok["access_token"].encode()).decode(),
                           installed_by=user["email"])
        db.link_chat("slack", f"{team}:{person}", user["email"])  # installing proves who they are: linked
        welcome = await send(f"{team}:{person}", f"Linked to {user['email']}. Send Hi or tell me what you want to test on your site.")
        if app_id := tok.get("app_id"):
            destination = "https://slack.com/app_redirect?" + urlencode({"app": app_id, "team": team})
        elif channel := welcome.get("channel"):
            destination = "https://slack.com/app_redirect?" + urlencode({"channel": channel, "team": team})
        else:
            destination = None
        return back(request, "connected", destination)

    @router.get("/auth/slack/chat")
    async def open_chat(user: dict = Depends(current_user)) -> RedirectResponse:
        link = db.chat_link("slack", user["email"])
        if not link:
            return RedirectResponse("/connect/slack", status_code=302)
        team, person = link["handle"].split(":", 1)
        channel = await _dm(team, person)
        destination = ("https://slack.com/app_redirect?" + urlencode({"channel": channel, "team": team})
                       if channel else f"https://app.slack.com/client/{quote(team, safe='')}")
        return RedirectResponse(destination, status_code=302)

    @router.post("/api/slack/disconnect")
    def disconnect(user: dict = Depends(current_user)) -> dict:
        db.delete_chat_link("slack", user["email"])  # the bot stays in the workspace for its other people
        return {"connected": False}

    return router


# ---------------------------------------------------------------- outbox

def _token(team: str) -> str | None:
    row = _store.get("db") and _store["db"].slack_team(team)
    if not row or not _store.get("fernet"):
        return None
    try:
        return _store["fernet"].decrypt(row["bot_token"].encode()).decode()
    except InvalidToken:
        return None  # the encryption key changed: they need to add Twigs again


async def _api(team: str, method: str, *, form: dict | None = None, **body) -> dict:
    token = _token(team)
    if not token:
        log.error("slack: no bot token for workspace %s", team)
        return {"ok": False, "error": "not_installed"}
    headers = {"Authorization": f"Bearer {token}"}
    r = await (channels.http.post(f"{API}/{method}", headers=headers, data=form) if form is not None
               else channels.http.post(f"{API}/{method}", headers=headers, json=body))
    out = r.json() if r.is_success else {"ok": False, "error": f"http {r.status_code}"}
    if not out.get("ok"):
        log.error("slack %s failed: %s", method, out.get("error"))
    return out


async def send(to: str, text: str, *, buttons: list[tuple[str, str]] = ()):
    """Text in the person's DM with the app, with (id, title) buttons under it."""
    team, user = to.split(":", 1)
    blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": _escape(text)[:3000] or " "}}]
    if buttons:
        blocks.append({"type": "actions", "elements": [
            {"type": "button", "action_id": f"twigs:{n}", "value": i, "text": {"type": "plain_text", "text": t[:75]}}
            for n, (i, t) in enumerate(buttons[:5])]})
    return await _api(team, "chat.postMessage", channel=user, text=text[:4000], blocks=blocks)


async def send_list(to: str, text: str, rows: list[tuple[str, str, str]]):
    """More than a few choices: a select menu of (id, title, description) rows."""
    team, user = to.split(":", 1)
    options = [{"value": i, "text": {"type": "plain_text", "text": t[:75]},
                **({"description": {"type": "plain_text", "text": d[:75]}} if d else {})} for i, t, d in rows[:100]]
    return await _api(team, "chat.postMessage", channel=user, text=text[:4000], blocks=[
        {"type": "section", "text": {"type": "mrkdwn", "text": _escape(text)[:3000] or " "}},
        {"type": "actions", "elements": [{"type": "static_select", "action_id": "twigs:pick", "options": options,
                                          "placeholder": {"type": "plain_text", "text": "Choose"}}]}])


async def _dm(team: str, user: str) -> str | None:
    key = f"{team}:{user}"
    if key not in _dms:
        opened = await _api(team, "conversations.open", users=user)
        if opened.get("ok"):
            _dms[key] = opened["channel"]["id"]
    return _dms.get(key)


async def send_image_file(to: str, path, caption: str = ""):
    """Upload a screenshot into the person's DM: private to them, no public link."""
    team, user = to.split(":", 1)
    data = path.read_bytes()
    up = await _api(team, "files.getUploadURLExternal", form={"filename": path.name, "length": str(len(data))})
    channel = await _dm(team, user)
    if not (up.get("ok") and channel):
        return up
    r = await channels.http.post(up["upload_url"], files={"file": (path.name, data, "image/png")})
    if r.is_error:
        log.error("slack upload failed: %s", r.status_code)
        return {"ok": False}
    return await _api(team, "files.completeUploadExternal", form={
        "files": json.dumps([{"id": up["file_id"], "title": caption or path.name}]),
        "channel_id": channel, "initial_comment": caption})
