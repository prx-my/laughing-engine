"""WhatsApp webhook: Meta's verify check, signatures, parsing, replies, the 24-hour fallback."""

import hashlib
import hmac
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import channels
import conversation
from channels import whatsapp

SECRET = "app-secret"
app = FastAPI()
app.include_router(whatsapp.router)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify-me")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123")
    monkeypatch.setenv("WHATSAPP_TEMPLATE_UPDATE", "twigs_update")
    whatsapp._seen.clear()
    return TestClient(app)


@pytest.fixture
def sent(monkeypatch):
    """Capture outgoing Graph API calls instead of hitting Meta."""
    calls = []

    def record(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={"messages": [{"id": "wamid.out"}]})

    monkeypatch.setattr(channels, "http", httpx.AsyncClient(transport=httpx.MockTransport(record)))
    return calls


def post(client, payload, secret=SECRET):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/api/webhooks/whatsapp", content=body, headers={"x-hub-signature-256": sig})


def inbound(message=None, status=None):
    value = {"messages": [message]} if message else {"statuses": [status]}
    return {"entry": [{"changes": [{"value": value}]}]}


TEXT = {"from": "919999999999", "id": "wamid.1", "type": "text", "text": {"body": "test the button"}}


def test_verify_challenge(client):
    q = {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"}
    assert client.get("/api/webhooks/whatsapp", params=q).text == "42"
    assert client.get("/api/webhooks/whatsapp", params={**q, "hub.verify_token": "nope"}).status_code == 403


def test_rejects_bad_or_missing_signature(client, monkeypatch):
    assert post(client, inbound(TEXT), secret="wrong").status_code == 401
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "")
    assert post(client, inbound(TEXT)).status_code == 401  # fails closed when unconfigured


def test_text_reaches_handler_once_and_gets_reply(client, sent):
    assert post(client, inbound(TEXT)).status_code == 200
    assert post(client, inbound(TEXT)).status_code == 200  # Meta retry, same id
    assert len(sent) == 1
    reply = sent[0]
    assert reply["to"] == "919999999999"
    assert reply["interactive"]["body"]["text"] == "Twigs got: test the button"
    assert [b["reply"]["id"] for b in reply["interactive"]["action"]["buttons"]] == ["approve", "reject"]


def test_button_tap_is_parsed(client, monkeypatch):
    got = []

    async def fake(msg):
        got.append(msg)

    monkeypatch.setattr(conversation, "handle", fake)
    tap = {"from": "919999999999", "id": "wamid.2", "type": "interactive",
           "interactive": {"type": "button_reply", "button_reply": {"id": "approve", "title": "Approve"}}}
    post(client, inbound(tap))
    assert got[0].button == "approve" and got[0].text == "Approve"


def test_closed_window_sends_template(client, sent):
    status = {"id": "wamid.out", "status": "failed", "recipient_id": "919999999999", "errors": [{"code": 131047}]}
    post(client, inbound(status=status))
    assert sent == [{"messaging_product": "whatsapp", "to": "919999999999", "type": "template",
                     "template": {"name": "twigs_update", "language": {"code": "en"}}}]


def test_delivery_statuses_are_ignored(client, sent):
    post(client, inbound(status={"id": "wamid.out", "status": "delivered", "recipient_id": "919999999999"}))
    assert sent == []
