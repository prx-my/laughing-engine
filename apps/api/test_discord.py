"""Discord: Ed25519 signatures, PING, /twig, buttons, the Change-something text box, the install that
links, the outbox (buttons, select, pictures), then a whole turn through the conversation — Discord faked."""

import asyncio
import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

import auth
import channels
import conversation
from channels import Message, discord
from conversation import Conversation
from db import DB
from settings import Settings
from test_whatsapp import PREVIEW, FakeChats, FakeOpencode, FakeTools, run

KEY = Ed25519PrivateKey.generate()
PUBLIC = KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
ME, WHO = "me@example.com", "4242"


def signed(body: bytes, key=KEY) -> dict:
    ts = "1700000000"
    return {"x-signature-timestamp": ts, "x-signature-ed25519": key.sign(ts.encode() + body).hex(),
            "content-type": "application/json"}


class FakeDiscord:
    def __init__(self):
        self.calls: list[tuple[str, str, object]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v10")
        ctype = request.headers.get("content-type", "")
        body = (json.loads(request.content) if ctype.startswith("application/json")
                else {k: v[0] for k, v in parse_qs(request.content.decode()).items()} if "urlencoded" in ctype
                else request.content)
        self.calls.append((request.method, path, body))
        if path == "/oauth2/token":
            return httpx.Response(200, json={"access_token": "user-tok"} if body.get("code") == "good" else {"error": "invalid_grant"})
        if path == "/users/@me":
            return httpx.Response(200, json={"id": WHO, "username": "me"})
        if request.headers.get("authorization") != "Bot bot-token":
            return httpx.Response(401)
        if path == "/users/@me/channels":
            return httpx.Response(200, json={"id": "dm-1"})
        return httpx.Response(200, json={"id": "m1"})

    def messages(self):
        return [(p, b) for m, p, b in self.calls if m == "POST" and p.startswith("/channels/")]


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
        discord_app_id="app-1", discord_public_key=PUBLIC, discord_bot_token="bot-token", discord_client_secret="cs",
        workspaces_dir=tmp_path / "ws",
    )
    db = DB(tmp_path / "app.db")
    fake = FakeDiscord()
    monkeypatch.setattr(channels, "http", httpx.AsyncClient(transport=httpx.MockTransport(fake)))
    discord._where.clear()
    discord._seen.clear()
    handled = Handled()
    app = FastAPI()
    app.include_router(discord.build_router(settings, db, auth.current_user_dependency(settings), handled))
    client = TestClient(app, follow_redirects=False)
    client.cookies.set(auth.SESSION_COOKIE, URLSafeTimedSerializer("test-secret").dumps({"email": ME}, salt="session"))
    return client, db, fake, handled


def interact(client, payload, key=KEY):
    body = json.dumps(payload).encode()
    return client.post("/api/webhooks/discord", content=body, headers=signed(body, key))


def install(client, code="good"):
    start = client.get("/auth/discord")
    url = urlparse(start.headers["location"])
    q = parse_qs(url.query)
    assert url.netloc == "discord.com" and q["scope"] == [discord.SCOPES] and q["permissions"] == [discord.PERMISSIONS]
    return client.get("/auth/discord/callback", params={"code": code, "state": q["state"][0]})


def test_signature():
    body = b'{"type":1}'
    h = signed(body)
    assert discord.valid_signature(body, h["x-signature-timestamp"], h["x-signature-ed25519"], PUBLIC)
    assert not discord.valid_signature(b'{"type":2}', h["x-signature-timestamp"], h["x-signature-ed25519"], PUBLIC)
    assert not discord.valid_signature(body, h["x-signature-timestamp"], "zz", PUBLIC)


def test_ping_answers_and_registers_twig(env):
    client, _, fake, _ = env
    assert interact(client, {"type": 1}).json() == {"type": 1}
    assert interact(client, {"type": 1}, key=Ed25519PrivateKey.generate()).status_code == 401  # Discord checks this too
    put = next(b for m, p, b in fake.calls if m == "PUT")
    assert put[0]["name"] == "twig" and put[0]["options"][0]["name"] == "change"


def test_install_links_in_one_step(env):
    client, db, fake, _ = env
    assert install(client).headers["location"] == "https://discord.com/channels/@me/dm-1"
    assert db.chat_user("discord", WHO) == ME
    path, body = fake.messages()[-1]
    assert path == "/channels/dm-1/messages" and body["content"].startswith("Linked to me@example.com")
    assert client.get("/api/discord").json()["connected"] is True
    assert install(client, code="bad").headers["location"].endswith("discord=failed")
    assert client.get("/auth/discord/chat").headers["location"] == "https://discord.com/channels/@me/dm-1"
    client.post("/api/discord/disconnect")
    assert db.chat_user("discord", WHO) is None
    assert client.get("/auth/discord/chat").headers["location"] == "/connect/discord"


def test_signed_out_install_signs_in_first(env):
    client, *_ = env
    client.cookies.clear()
    assert client.get("/auth/discord").headers["location"] == "http://localhost:3000/auth/google?next=%2Fauth%2Fdiscord"


def test_an_unlinked_person_is_told_privately(env):
    client, _, _, handled = env
    r = interact(client, {"id": "i1", "type": 2, "channel_id": "c1", "member": {"user": {"id": WHO}},
                          "data": {"name": "twig", "options": [{"name": "change", "value": "hi"}]}}).json()
    assert r["type"] == 4 and r["data"]["flags"] == 64 and "Add to Discord" in r["data"]["content"]
    assert handled.msgs == []


def test_twig_buttons_and_the_text_box(env):
    client, db, _, handled = env
    db.link_chat("discord", WHO, ME)
    r = interact(client, {"id": "i1", "type": 2, "channel_id": "c1", "member": {"user": {"id": WHO}},
                          "data": {"name": "twig", "options": [{"name": "change", "value": "make the button green"}]}})
    assert r.json() == {"type": 4, "data": {"content": "> make the button green", "allowed_mentions": {"parse": []}}}
    assert discord._where[WHO] == "c1"  # replies go where /twig was used
    assert interact(client, {"id": "i2", "type": 3, "channel_id": "c1", "member": {"user": {"id": WHO}},
                             "data": {"custom_id": "approve", "component_type": 2}}).json() == {"type": 6}
    assert interact(client, {"id": "i3", "type": 3, "channel_id": "c1", "member": {"user": {"id": WHO}},
                             "data": {"custom_id": "twig_pick", "component_type": 3, "values": ["q:1"]}}).json() == {"type": 6}
    box = interact(client, {"id": "i4", "type": 3, "channel_id": "c1", "member": {"user": {"id": WHO}},
                            "data": {"custom_id": "tweak", "component_type": 2}}).json()
    assert box["type"] == 9  # Change something: a text box, not a message
    interact(client, {"id": "i5", "type": 5, "channel_id": "c1", "member": {"user": {"id": WHO}},
                      "data": {"custom_id": "twig_text", "components": [{"type": 1, "components": [{"type": 4, "custom_id": "text", "value": "bigger"}]}]}})
    assert [(m.text, m.button) for m in handled.msgs] == [
        ("make the button green", None), ("", "approve"), ("", "q:1"), ("bigger", None)]


def test_outbox(env, tmp_path):
    _, _, fake, _ = env
    discord._where[WHO] = "c1"
    asyncio.run(discord.send(WHO, "Looks right?", buttons=[("approve", "Looks good, publish"), ("tweak", "Change something")]))
    path, body = fake.messages()[-1]
    assert path == "/channels/c1/messages" and body["allowed_mentions"] == {"parse": []}
    assert [(b["custom_id"], b["label"]) for b in body["components"][0]["components"]] == [
        ("approve", "Looks good, publish"), ("tweak", "Change something")]
    asyncio.run(discord.send_list(WHO, "Pick", [("q:0", "Red", ""), ("q:1", "Blue", "calmer")]))
    sel = fake.messages()[-1][1]["components"][0]["components"][0]
    assert sel["type"] == 3 and [o["value"] for o in sel["options"]] == ["q:0", "q:1"]
    shot = tmp_path / "1-after-mobile.png"
    shot.write_bytes(b"\x89PNG")
    asyncio.run(discord.send_image_file(WHO, shot, "After: green"))
    raw = fake.messages()[-1][1]
    assert b"\x89PNG" in raw and b"After: green" in raw  # multipart: payload_json + the file


def test_a_whole_turn_through_the_conversation(env, tmp_path, monkeypatch):
    """/twig starts a chat; the preview comes back as two pictures and buttons in the same channel."""
    _, db, fake, _ = env
    db.link_chat("discord", WHO, ME)
    db.add_project("demo", "Signup demo", "https://github.com/x/demo.git", str(tmp_path / "demo"), ME)
    discord._where[WHO] = "c1"
    monkeypatch.setattr(conversation, "POLL_SECONDS", 0)
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"\x89PNG")
    oc = FakeOpencode()
    convo = Conversation(db, FakeChats(db, oc), oc, FakeTools(shot), "https://twig.example.com")
    convo.chats.turn = [PREVIEW]
    run(convo, Message("discord", WHO, "change the button", None, "i9"))
    sent = fake.messages()
    assert all(p == "/channels/c1/messages" for p, _ in sent)
    assert sent[0][1]["content"].startswith("On it, working on Signup demo")
    assert sum(1 for _, b in sent if isinstance(b, bytes)) == 2  # before and after pictures
    last = sent[-1][1]
    assert last["content"] == "Here's the new button. Does it look right?"
    assert [b["custom_id"] for b in last["components"][0]["components"]] == ["approve", "tweak", "new"]
