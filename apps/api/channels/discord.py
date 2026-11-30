"""Discord adapter, interactions only (no Gateway, no always-on connection).

- Install = link: "Add to Discord" is OAuth with bot + applications.commands + identify. It adds the
  bot to the person's server and tells us their Discord user id, so (discord, <user id>) is linked
  to the signed-in Twigs user straight away.
- In: POST /api/webhooks/discord, signed by Discord (Ed25519 over timestamp + body):
    /twig <change>   a new message for the conversation (a change, or a reply)
    our buttons      the same ids the conversation uses (approve, start, q:0, ...)
    "Change something" opens a text box (a modal); what they type comes in as a plain message
- Out: the bot posts in the channel where the person last used /twig (or their DM with the bot),
  with buttons, a select menu, or screenshots as attachments. Bot posts have no 15-minute limit,
  unlike interaction replies.
"""

import json
import logging
import secrets
from urllib.parse import quote, urlencode

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer

import channels
from channels import Message
from db import DB
from settings import Settings

log = logging.getLogger(__name__)
API = "https://discord.com/api/v10"
SCOPES = "bot applications.commands identify"
PERMISSIONS = str(1024 | 2048 | 32768 | 65536)  # view channel, send messages, attach files, read history
STATE_COOKIE = "le_discord_state"
STATE_MAX_AGE = 600
COMMAND = {"name": "twig", "description": "Ask Twigs for a change to your site, or reply to it", "type": 1,
           "contexts": [0, 1], "integration_types": [0],
           "options": [{"type": 3, "name": "change", "description": "What to change, or your reply", "required": True}]}
TWEAK = "tweak"  # the conversation's "Change something" button: here it opens a text box
# shortcut: in memory, lost on restart: where each person last used /twig (a restart falls back to their DM)
_where: dict[str, str] = {}
_seen: set[str] = set()
_bot: dict = {}  # the bot token, set by build_router for the outbox


def valid_signature(body: bytes, timestamp: str, signature: str, public_key: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(bytes.fromhex(signature), timestamp.encode() + body)
        return True
    except (InvalidSignature, ValueError):
        return False


def person(payload: dict) -> str | None:
    return ((payload.get("member") or {}).get("user") or payload.get("user") or {}).get("id")


def parse(payload: dict) -> Message | None:
    """/twig text, a button tap, a select pick or a typed reply in the text box, as one Message."""
    who, data, kind = person(payload), payload.get("data") or {}, payload.get("type")
    if not who:
        return None
    if kind == 2 and data.get("name") == COMMAND["name"]:
        text = next((o.get("value", "") for o in data.get("options") or [] if o.get("name") == "change"), "")
        return Message("discord", who, str(text), None, payload.get("id", ""))
    if kind == 3:  # a button (custom_id) or a select (values)
        value = (data.get("values") or [None])[0] or data.get("custom_id")
        return Message("discord", who, "", value, payload.get("id", "")) if value else None
    if kind == 5:  # the text box
        text = next((c.get("value", "") for row in data.get("components") or [] for c in row.get("components") or []), "")
        return Message("discord", who, text, None, payload.get("id", ""))
    return None


def build_router(settings: Settings, db: DB, current_user, conversation) -> APIRouter:
    router = APIRouter()
    signer = URLSafeTimedSerializer(settings.session_secret)
    _bot["token"] = settings.discord_bot_token
    configured = bool(settings.discord_app_id and settings.discord_public_key and settings.discord_bot_token
                      and settings.discord_client_secret)

    def base(request: Request) -> str:
        return settings.base_for(request.headers.get("x-forwarded-host") or request.headers.get("host"))

    def back(request: Request, result: str, destination: str | None = None) -> RedirectResponse:
        resp = RedirectResponse(destination or f"{base(request)}/connect?discord={result}", status_code=302)
        resp.delete_cookie(STATE_COOKIE, path="/")
        return resp

    async def register_command() -> None:
        """Make /twig exist (bulk overwrite, so running it again changes nothing)."""
        r = await channels.http.put(f"{API}/applications/{settings.discord_app_id}/commands",
                                    headers={"Authorization": f"Bot {settings.discord_bot_token}"}, json=[COMMAND])
        if r.is_error:
            log.error("discord: registering /twig failed: %s %s", r.status_code, r.text[:200])

    @router.post("/api/webhooks/discord")
    async def interactions(request: Request, tasks: BackgroundTasks):
        body = await request.body()
        if not configured or not valid_signature(body, request.headers.get("x-signature-timestamp", ""),
                                                 request.headers.get("x-signature-ed25519", ""), settings.discord_public_key):
            raise HTTPException(401)  # Discord also sends bad signatures on purpose and expects a 401
        payload = json.loads(body)
        if payload.get("type") == 1:  # PING: Discord checking the URL when it's saved in the portal
            tasks.add_task(register_command)
            return {"type": 1}
        who = person(payload)
        if who and not db.chat_user("discord", who):
            return {"type": 4, "data": {"flags": 64, "content":
                    f"To use Twigs here, open {base(request)}/connect and click Add to Discord."}}
        if payload.get("channel_id") and who:
            _where[who] = payload["channel_id"]
        data = payload.get("data") or {}
        if payload.get("type") == 3 and data.get("custom_id") == TWEAK:  # Change something: ask in a text box
            return {"type": 9, "data": {"custom_id": "twig_text", "title": "Change something", "components": [
                {"type": 1, "components": [{"type": 4, "custom_id": "text", "label": "What should change?",
                                            "style": 2, "required": True, "max_length": 1000}]}]}}
        msg = parse(payload)
        if msg and msg.id not in _seen:
            _seen.add(msg.id)
            tasks.add_task(conversation.handle, msg)
        if payload.get("type") == 3:
            return {"type": 6}  # a tap: acknowledged, the reply comes as a new message
        text = (msg.text if msg else "").strip()
        return {"type": 4, "data": {"content": f"> {text[:1900]}" if text else "Got it.", "allowed_mentions": {"parse": []}}}

    @router.get("/api/discord")
    def status(user: dict = Depends(current_user)) -> dict:
        link = db.chat_link("discord", user["email"])
        return {"configured": configured, "connected": bool(link), "since": link["linked_at"] if link else None}

    @router.get("/auth/discord")
    def install(request: Request) -> RedirectResponse:
        """Add to Discord. Signed out? Sign in to Twigs first, then come back here."""
        try:
            user = current_user(request)
        except HTTPException:
            return RedirectResponse(f"{base(request)}/auth/google?next={quote('/auth/discord', safe='')}", status_code=302)
        if not configured:
            return back(request, "unconfigured")
        state = secrets.token_urlsafe(24)
        query = urlencode({"client_id": settings.discord_app_id, "scope": SCOPES, "permissions": PERMISSIONS,
                           "response_type": "code", "redirect_uri": f"{base(request)}/auth/discord/callback", "state": state})
        resp = RedirectResponse(f"https://discord.com/oauth2/authorize?{query}", status_code=302)
        resp.set_cookie(STATE_COOKIE, signer.dumps({"state": state, "user": user["email"]}, salt="discord-state"),
                        max_age=STATE_MAX_AGE, httponly=True, secure=base(request).startswith("https://"),
                        samesite="lax", path="/")
        return resp

    @router.get("/auth/discord/callback")
    async def callback(request: Request, code: str = "", state: str = "", error: str = "",
                       user: dict = Depends(current_user)) -> RedirectResponse:
        try:
            saved = signer.loads(request.cookies.get(STATE_COOKIE, ""), salt="discord-state", max_age=STATE_MAX_AGE)
        except BadSignature:
            return back(request, "expired")
        if saved["user"] != user["email"] or not secrets.compare_digest(saved["state"], state):
            return back(request, "expired")
        if error or not code:
            return back(request, "denied")
        tok = await channels.http.post(f"{API}/oauth2/token", data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": f"{base(request)}/auth/discord/callback",
            "client_id": settings.discord_app_id, "client_secret": settings.discord_client_secret})
        access = tok.json().get("access_token") if tok.is_success else None
        me = await channels.http.get(f"{API}/users/@me", headers={"Authorization": f"Bearer {access}"}) if access else None
        who = me.json().get("id") if me is not None and me.is_success else None
        if not who:
            log.error("discord install failed: %s", tok.status_code)
            return back(request, "failed")
        db.link_chat("discord", who, user["email"])  # installing proves who they are: linked
        await register_command()
        dm = await _dm_channel(who)
        if dm:
            _where.setdefault(who, dm)
        await send(who, f"Linked to {user['email']}. Use /twig with Hi to say hello, or tell me what you want to change on your site.")
        return back(request, "connected", _dm_url(dm) if dm else None)

    @router.get("/auth/discord/chat")
    async def open_chat(user: dict = Depends(current_user)) -> RedirectResponse:
        link = db.chat_link("discord", user["email"])
        if not link:
            return RedirectResponse("/connect/discord", status_code=302)
        dm = await _dm_channel(link["handle"])
        return RedirectResponse(_dm_url(dm) if dm else "https://discord.com/channels/@me", status_code=302)

    @router.post("/api/discord/disconnect")
    def disconnect(user: dict = Depends(current_user)) -> dict:
        db.delete_chat_link("discord", user["email"])
        return {"connected": False}

    return router


# ---------------------------------------------------------------- outbox

def _auth() -> dict:
    return {"Authorization": f"Bot {_bot.get('token', '')}"}


async def _dm_channel(who: str) -> str | None:
    r = await channels.http.post(f"{API}/users/@me/channels", headers=_auth(), json={"recipient_id": who})
    return r.json()["id"] if r.is_success else None


def _dm_url(channel: str) -> str:
    return f"https://discord.com/channels/@me/{quote(channel, safe='')}"


async def _channel(who: str) -> str | None:
    """Where /twig was last used, else the person's DM with the bot (they share a server with it)."""
    if who not in _where and (dm := await _dm_channel(who)):
        _where.setdefault(who, dm)
    return _where.get(who)


async def _post(who: str, **kw):
    channel = await _channel(who)
    if not channel:
        log.error("discord: nowhere to reach %s", who)
        return None
    r = await channels.http.post(f"{API}/channels/{channel}/messages", headers=_auth(), **kw)
    if r.is_error:
        log.error("discord send failed: %s %s", r.status_code, r.text[:200])
    return r


async def send(to: str, text: str, *, buttons: list[tuple[str, str]] = ()):
    msg = {"content": text[:2000] or "…", "allowed_mentions": {"parse": []}}
    if buttons:
        msg["components"] = [{"type": 1, "components": [
            {"type": 2, "style": 1 if n == 0 else 2, "label": t[:80], "custom_id": i[:100]}
            for n, (i, t) in enumerate(buttons[:5])]}]
    return await _post(to, json=msg)


async def send_list(to: str, text: str, rows: list[tuple[str, str, str]]):
    options = [{"value": i[:100], "label": t[:100], **({"description": d[:100]} if d else {})} for i, t, d in rows[:25]]
    return await _post(to, json={"content": text[:2000], "allowed_mentions": {"parse": []}, "components": [
        {"type": 1, "components": [{"type": 3, "custom_id": "twig_pick", "placeholder": "Choose", "options": options}]}]})


async def send_image_file(to: str, path, caption: str = ""):
    return await _post(to, data={"payload_json": json.dumps({"content": caption[:2000], "allowed_mentions": {"parse": []},
                                                            "attachments": [{"id": 0, "filename": path.name}]})},
                       files={"files[0]": (path.name, path.read_bytes(), "image/png")})
