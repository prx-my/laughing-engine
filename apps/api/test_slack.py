"""Slack: signatures, the one-step install that links, DMs and button taps in, and the outbox
(blocks, selects, screenshot uploads), then a whole turn through the conversation — Slack faked."""

import asyncio
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

import auth
import channels
import conversation
from channels import Message, slack
from conversation import Conversation
from db import DB
from settings import Settings
from test_whatsapp import PREVIEW, FakeChats, FakeOpencode, FakeTools, run

SIGNING = "signing-secret"
ME = "me@example.com"
TEAM, PERSON = "T1", "U1"
HANDLE = f"{TEAM}:{PERSON}"


def signed(body: bytes, secret=SIGNING, ts=None) -> dict:
    ts = str(int(ts or time.time()))
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:".encode() + body, hashlib.sha256).hexdigest()
    return {"x-slack-request-timestamp": ts, "x-slack-signature": sig}


class FakeSlack:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self.uploaded: list[bytes] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "files.example":
            self.uploaded.append(request.content)
            return httpx.Response(200)
        method = request.url.path.rsplit("/", 1)[-1]
        if request.headers.get("content-type", "").startswith("application/json"):
            body = json.loads(request.content)
        else:
            body = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        self.calls.append((method, body))
        if method == "oauth.v2.access":
            if body.get("code") != "good":
                return httpx.Response(200, json={"ok": False, "error": "invalid_code"})
            return httpx.Response(200, json={"ok": True, "access_token": "xoxb-1", "app_id": "A1", "bot_user_id": "B1",
                                             "team": {"id": TEAM, "name": "Acme"}, "authed_user": {"id": PERSON}})
        if request.headers.get("authorization") != "Bearer xoxb-1":
            return httpx.Response(200, json={"ok": False, "error": "invalid_auth"})
        if method == "files.getUploadURLExternal":
            return httpx.Response(200, json={"ok": True, "upload_url": "https://files.example/up", "file_id": "F1"})
        if method == "conversations.open":
            return httpx.Response(200, json={"ok": True, "channel": {"id": "D1"}})
        return httpx.Response(200, json={"ok": True})

    def posts(self):
        return [b for m, b in self.calls if m == "chat.postMessage"]


class Handled:
    def __init__(self):
        self.msgs: list[Message] = []

    async def handle(self, msg):
        self.msgs.append(msg)


@pytest.fixture
def env(tmp_path, monkeypatch):
    settings = Settings(
        public_urls=("http://localhost:3000",), google_client_id="g", google_client_secret="g",
        session_secret="test-secret", allowed_emails=frozenset(), session_hours=1,
        slack_client_id="cid", slack_client_secret="csecret", slack_signing_secret=SIGNING,
        token_encryption_key=Fernet.generate_key().decode(), workspaces_dir=tmp_path / "ws",
    )
    db = DB(tmp_path / "app.db")
    fake = FakeSlack()
    monkeypatch.setattr(channels, "http", httpx.AsyncClient(transport=httpx.MockTransport(fake)))
    slack._seen.clear()
    slack._dms.clear()
    handled = Handled()
    app = FastAPI()
    app.include_router(slack.build_router(settings, db, auth.current_user_dependency(settings), handled))
    client = TestClient(app, follow_redirects=False)
    client.cookies.set(auth.SESSION_COOKIE, URLSafeTimedSerializer("test-secret").dumps({"email": ME}, salt="session"))
    return client, db, fake, handled


def install(client, code="good"):
    start = client.get("/auth/slack")
    url = urlparse(start.headers["location"])
    q = parse_qs(url.query)
    assert url.netloc == "slack.com" and q["scope"] == [slack.SCOPES]
    assert q["redirect_uri"] == ["http://localhost:3000/auth/slack/callback"]
    return client.get("/auth/slack/callback", params={"code": code, "state": q["state"][0]})


def test_signature():
    body, now = b'{"a":1}', time.time()
    h = signed(body, ts=now)
    assert slack.valid_signature(body, h["x-slack-request-timestamp"], h["x-slack-signature"], SIGNING, now)
    assert not slack.valid_signature(body, h["x-slack-request-timestamp"], h["x-slack-signature"], "other", now)
    assert not slack.valid_signature(b'{"a":2}', h["x-slack-request-timestamp"], h["x-slack-signature"], SIGNING, now)
    assert not slack.valid_signature(body, h["x-slack-request-timestamp"], h["x-slack-signature"], SIGNING, now + 600)  # replayed


def test_install_links_in_one_step_and_says_hello(env):
    client, db, fake, _ = env
    assert install(client).headers["location"] == "https://slack.com/app_redirect?app=A1&team=T1"
    team = db.slack_team(TEAM)
    assert team["team_name"] == "Acme" and "xoxb-1" not in team["bot_token"]  # stored encrypted
    assert db.chat_user("slack", HANDLE) == ME
    assert fake.posts()[-1]["channel"] == PERSON and "Linked to me@example.com" in fake.posts()[-1]["text"]
    assert client.get("/api/slack").json() == {"configured": True, "connected": True, "team": "Acme",
                                                "since": db.chat_link("slack", ME)["linked_at"]}
    assert client.get("/auth/slack/chat").headers["location"] == "https://slack.com/app_redirect?channel=D1&team=T1"
    client.post("/api/slack/disconnect")
    assert db.chat_user("slack", HANDLE) is None
    assert client.get("/auth/slack/chat").headers["location"] == "/connect/slack"


def test_a_refused_or_forged_install_links_nobody(env):
    client, db, _, _ = env
    assert install(client, code="bad").headers["location"].endswith("/connect?slack=failed")
    assert client.get("/auth/slack/callback", params={"code": "good", "state": "forged"}).headers["location"].endswith("expired")
    assert db.chat_user("slack", HANDLE) is None


def test_signed_out_install_signs_in_first(env):
    client, *_ = env
    client.cookies.clear()
    assert client.get("/auth/slack").headers["location"] == "http://localhost:3000/auth/google?next=%2Fauth%2Fslack"


def test_events_in(env):
    client, _, _, handled = env
    url = json.dumps({"type": "url_verification", "challenge": "abc"}).encode()
    assert client.post("/api/webhooks/slack", content=url, headers=signed(url)).json() == {"challenge": "abc"}
    assert client.post("/api/webhooks/slack", content=url, headers=signed(url, secret="wrong")).status_code == 401

    def event(eid, **ev):
        return json.dumps({"type": "event_callback", "team_id": TEAM, "event_id": eid,
                           "event": {"type": "message", "channel_type": "im", "channel": "D1", "user": PERSON, **ev}}).encode()
    for body in (event("E1", text="make the button green"), event("E1", text="make the button green"),  # a retry
                 event("E2", text="from us", bot_id="B1"), event("E3", text="edited", subtype="message_changed")):
        assert client.post("/api/webhooks/slack", content=body, headers=signed(body)).status_code == 200
    assert handled.msgs == [Message("slack", HANDLE, "make the button green", None, "E1")]


def test_button_taps_and_picks_in(env):
    client, _, _, handled = env
    for act in ({"type": "button", "value": "approve", "text": {"type": "plain_text", "text": "Looks good, publish"}, "action_ts": "1"},
                {"type": "static_select", "selected_option": {"value": "q:2", "text": {"type": "plain_text", "text": "Blue"}}, "action_ts": "2"}):
        payload = {"type": "block_actions", "team": {"id": TEAM}, "user": {"id": PERSON}, "actions": [act]}
        body = urlencode({"payload": json.dumps(payload)}).encode()
        assert client.post("/api/webhooks/slack/actions", content=body,
                           headers={**signed(body), "content-type": "application/x-www-form-urlencoded"}).status_code == 200
    assert [(m.button, m.text) for m in handled.msgs] == [("approve", "Looks good, publish"), ("q:2", "Blue")]


def test_outbox(env, tmp_path):
    client, _, fake, _ = env
    install(client)
    asyncio.run(slack.send(HANDLE, "a <b> & c", buttons=[("approve", "Looks good, publish"), ("new", "New change")]))
    post = fake.posts()[-1]
    assert post["channel"] == PERSON and post["blocks"][0]["text"]["text"] == "a &lt;b&gt; &amp; c"
    assert [(e["value"], e["text"]["text"]) for e in post["blocks"][1]["elements"]] == [("approve", "Looks good, publish"), ("new", "New change")]
    asyncio.run(slack.send_list(HANDLE, "Pick one", [("q:0", "Red", ""), ("q:1", "Blue", "calmer")]))
    sel = fake.posts()[-1]["blocks"][1]["elements"][0]
    assert sel["type"] == "static_select" and [o["value"] for o in sel["options"]] == ["q:0", "q:1"]
    shot = tmp_path / "1-after-mobile.png"
    shot.write_bytes(b"\x89PNG")
    asyncio.run(slack.send_image_file(HANDLE, shot, "After: green button"))
    assert fake.uploaded and b"\x89PNG" in fake.uploaded[0]
    done = next(b for m, b in fake.calls if m == "files.completeUploadExternal")
    assert done["channel_id"] == "D1" and json.loads(done["files"])[0]["id"] == "F1"


def test_a_whole_turn_through_the_conversation(env, tmp_path, monkeypatch):
    """A Slack DM starts a chat; the preview comes back as two uploaded pictures and Slack buttons."""
    client, db, fake, _ = env
    install(client)
    db.add_project("demo", "Signup demo", "https://github.com/x/demo.git", str(tmp_path / "demo"), ME)
    monkeypatch.setattr(conversation, "POLL_SECONDS", 0)
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"\x89PNG")
    oc = FakeOpencode()
    convo = Conversation(db, FakeChats(db, oc), oc, FakeTools(shot), "https://twig.example.com")
    convo.chats.turn = [PREVIEW]

    run(convo, Message("slack", HANDLE, "change the button", None, "E9"))

    texts = [p["text"] for p in fake.posts()]
    assert texts[-3].startswith("On it, working on Signup demo") and "Follow along in the app" in texts[-2]
    assert len(fake.uploaded) == 2  # before and after
    last = fake.posts()[-1]
    assert last["text"] == "Here's the new button. Does it look right?"
    assert [e["value"] for e in last["blocks"][1]["elements"]] == ["approve", "tweak", "new"]


def test_an_unlinked_person_is_told_how_to_connect(env, tmp_path):
    client, db, fake, _ = env
    install(client)
    db.delete_chat_link("slack", ME)
    oc = FakeOpencode()
    convo = Conversation(db, FakeChats(db, oc), oc, FakeTools(tmp_path / "x.png"), "https://twig.example.com")
    run(convo, Message("slack", HANDLE, "hello", None, "E10"))
    assert fake.posts()[-1]["text"] == "Hi! To use Twigs here, open https://twig.example.com/connect and click Add to Slack."
