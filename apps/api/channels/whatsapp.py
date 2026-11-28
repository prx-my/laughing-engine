"""WhatsApp Cloud API adapter: Meta's webhook in, Graph API messages out."""

import hashlib
import hmac
import json
import logging
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response

import channels
import conversation
from channels import Message

router = APIRouter()
log = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com/v23.0"
WINDOW_CLOSED = 131047  # free-form message sent >24h after the user's last message
# shortcut: in-memory dedupe of Meta's retries, lost on restart and not shared across workers; move to the DB before running >1 worker
_seen: set[str] = set()


@router.get("/api/webhooks/whatsapp")
def verify(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
):
    expected = os.environ.get("WHATSAPP_VERIFY_TOKEN", "").encode()
    if mode == "subscribe" and expected and hmac.compare_digest(token.encode(), expected):
        return Response(challenge, media_type="text/plain")
    raise HTTPException(403)


@router.post("/api/webhooks/whatsapp")
async def receive(request: Request, tasks: BackgroundTasks):
    body = await request.body()
    secret = os.environ.get("WHATSAPP_APP_SECRET", "").encode()
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(request.headers.get("x-hub-signature-256", "").encode(), expected.encode()):
        raise HTTPException(401)

    payload = json.loads(body)
    for msg in parse(payload):
        if msg.id not in _seen:
            _seen.add(msg.id)
            tasks.add_task(conversation.handle, msg)
    for to in closed_windows(payload):
        tasks.add_task(send_template, to)
    return {"ok": True}  # answer fast; Meta retries anything slow or non-200


def parse(payload: dict) -> list[Message]:
    out = []
    for value in _values(payload):
        for m in value.get("messages", []):
            kind, text, button = m.get("type"), "", None
            if kind == "text":
                text = m["text"]["body"]
            elif kind == "interactive":  # tap on our reply buttons
                reply = m["interactive"].get("button_reply") or m["interactive"].get("list_reply") or {}
                text, button = reply.get("title", ""), reply.get("id")
            elif kind == "button":  # tap on a template quick-reply
                text, button = m["button"].get("text", ""), m["button"].get("payload")
            out.append(Message("whatsapp", m["from"], text, button, m["id"]))
    return out


def closed_windows(payload: dict) -> list[str]:
    """Recipients whose free-form message failed because the 24-hour window had closed."""
    return [
        s["recipient_id"]
        for value in _values(payload)
        for s in value.get("statuses", [])
        if s.get("status") == "failed" and any(e.get("code") == WINDOW_CLOSED for e in s.get("errors", []))
    ]


def _values(payload: dict):
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            yield change.get("value", {})


async def send(
    to: str,
    text: str,
    *,
    buttons: list[tuple[str, str]] = (),
    image_url: str | None = None,
    document_url: str | None = None,
    filename: str = "report.pdf",
):
    """Send text, optionally with up to 3 (id, title) reply buttons, an image, or a document."""
    if buttons:
        msg = {
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": text},
                "action": {"buttons": [{"type": "reply", "reply": {"id": i, "title": t[:20]}} for i, t in buttons[:3]]},
            },
        }
        if image_url:
            msg["interactive"]["header"] = {"type": "image", "image": {"link": image_url}}
    elif image_url:
        msg = {"type": "image", "image": {"link": image_url, "caption": text}}
    elif document_url:
        msg = {"type": "document", "document": {"link": document_url, "caption": text, "filename": filename}}
    else:
        msg = {"type": "text", "text": {"body": text}}
    return await _post({"to": to, **msg})


async def send_template(to: str):
    """Re-open a closed window. The template has no variables; its quick-reply tap brings the user back."""
    name = os.environ.get("WHATSAPP_TEMPLATE_UPDATE", "")
    if not name:
        log.error("window closed for a recipient but WHATSAPP_TEMPLATE_UPDATE is not set")
        return None
    # language must match the one the template was approved in
    return await _post({"to": to, "type": "template", "template": {"name": name, "language": {"code": "en"}}})


async def _post(msg: dict):
    r = await channels.http.post(
        f"{GRAPH}/{os.environ.get('WHATSAPP_PHONE_NUMBER_ID', '')}/messages",
        headers={"Authorization": f"Bearer {os.environ.get('WHATSAPP_TOKEN', '')}"},
        json={"messaging_product": "whatsapp", **msg},
    )
    if r.is_error:
        log.error("whatsapp send failed: %s %s", r.status_code, r.text)
    return r
