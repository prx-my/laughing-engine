"""WhatsApp: Meta's verify check, signatures, parsing, the 24-hour fallback, linking by code,
and the bridge to the agent's chats (messages in, the agent's text and cards out)."""

import asyncio
import hashlib
import hmac
import json

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

import channels
import conversation
from channels import Message, whatsapp
from conversation import APPROVE, Conversation
from db import DB

SECRET = "app-secret"
PHONE = "919999999999"
APP = "https://twig.example.com"
ME = "a@example.com"


def fake_user(request: Request) -> dict:
    email = request.headers.get("x-test-user")
    if not email:
        raise HTTPException(401)
    return {"email": email}


# ------------------------------------------------------------ fakes for the agent side

class FakeOpencode:
    """Answers like opencode v2: a user message, the agent's messages, then an idle marker."""

    def __init__(self):
        self.log: dict[str, list[dict]] = {}
        self.perms: list[dict] = []
        self.replies: list[tuple] = []
        self.questions: list[dict] = []
        self.answers: list[tuple] = []

    async def messages(self, sid):
        return list(self.log.get(sid, []))

    async def permission_requests(self, sid):
        return self.perms

    async def reply_permission(self, sid, request_id, decision):
        self.replies.append((request_id, decision))

    async def forms(self, sid):
        return self.questions

    async def reply_form(self, sid, form_id, answer):
        self.answers.append((form_id, answer))
        self.questions = []


class FakeChats:
    async def wire_agent(self, chat):
        pass

    def __init__(self, db, oc):
        self.db, self.oc = db, oc
        self.turn: list[dict] = []  # what the agent does on the next prompt
        self.said: list[str] = []

    def _answer(self, sid, text):
        n = len(self.oc.log.setdefault(sid, []))
        self.oc.log[sid] += [{"id": f"u{n}", "type": "user", "text": text},
                             *[{**m, "id": f"a{n}-{i}"} for i, m in enumerate(self.turn)],
                             {"id": f"i{n}", "type": "idle"}]

    async def start(self, p, user, text):
        self.db.add_chat(id="c0ffee00", project=p["slug"], user_email=user, session_id="s1", title=text[:60],
                         branch="le/c0ffee00", directory="/tmp/x")
        self.said.append(text)
        self._answer("s1", text)
        return self.db.chat("c0ffee00")

    async def say(self, chat, text):
        self.said.append(text)
        self._answer(chat["session_id"], text)


class FakeTools:
    def __init__(self, shot):
        self.shot = shot

    def shot_file(self, chat_id, name):
        return self.shot

    async def live(self, chat_id, wait=0):
        return {"live_url": "https://demo-git-le-c0ffee00.vercel.app"}


def says(text):
    return {"type": "assistant", "content": [{"type": "text", "text": text}]}


def tool(name, result):
    return {"type": "tool", "name": f"laughing-engine_{name}",
            "state": {"status": "completed", "content": [{"type": "text", "text": json.dumps(result)}]}}


PREVIEW = {"type": "assistant", "content": [
    tool("show_preview", {"kind": "preview", "n": 1, "path": "/", "summary": "Button says Start free trial",
                          "shots": {s: {"desktop": f"/api/chats/c0ffee00/shots/1-{s}-desktop.png",
                                        "mobile": f"/api/chats/c0ffee00/shots/1-{s}-mobile.png"} for s in ("before", "after")}}),
    {"type": "text", "text": "Here's the new button. Does it look right?"},
]}
LIVE = {"type": "assistant", "content": [
    tool("publish", {"kind": "live", "branch": "le/c0ffee00", "live_url": "https://demo-git-le-c0ffee00.vercel.app", "state": "ready"}),
    {"type": "text", "text": "It's live on its own link. Your real site hasn't changed."},
]}


# ------------------------------------------------------------ fixtures

@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "app.db")
    d.add_project("demo", "Signup demo", "https://github.com/x/demo.git", str(tmp_path / "demo"), "seed")
    return d


@pytest.fixture
def oc():
    return FakeOpencode()


@pytest.fixture
def convo(db, oc, tmp_path, monkeypatch):
    monkeypatch.setattr(conversation, "POLL_SECONDS", 0)
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"\x89PNG fake")
    c = Conversation(db, FakeChats(db, oc), oc, FakeTools(shot), APP)
    return c


@pytest.fixture
def client(monkeypatch, db, convo):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", SECRET)
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify-me")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123")
    monkeypatch.setenv("WHATSAPP_TEMPLATE_UPDATE", "twigs_update")
    whatsapp._seen.clear()
    whatsapp._number.clear()
    app = FastAPI()
    app.include_router(whatsapp.build_router(db, fake_user, convo))
    return TestClient(app)


@pytest.fixture
def sent(monkeypatch):
    """Capture outgoing Graph API calls instead of hitting Meta."""
    calls = []

    def graph(request):
        if request.method == "GET":  # the bot's own number
            return httpx.Response(200, json={"display_phone_number": "+91 81784 65273"})
        if request.url.path.endswith("/media"):
            calls.append({"upload": True})
            return httpx.Response(200, json={"id": "media-1"})
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={"messages": [{"id": "wamid.out"}]})

    monkeypatch.setattr(channels, "http", httpx.AsyncClient(transport=httpx.MockTransport(graph)))
    return calls


def post(client, payload, secret=SECRET):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/api/webhooks/whatsapp", content=body, headers={"x-hub-signature-256": sig})


def inbound(message=None, status=None):
    value = {"messages": [message]} if message else {"statuses": [status]}
    return {"entry": [{"changes": [{"value": value}]}]}


n = 0


def text(body, phone=PHONE):
    global n
    n += 1
    return inbound({"from": phone, "id": f"wamid.{n}", "type": "text", "text": {"body": body}})


def link(client, sent, email=ME, phone=PHONE):
    code = client.post("/api/whatsapp/link", headers={"x-test-user": email}).json()["code"]
    post(client, text(f"link {code}", phone))
    sent.clear()
    return code


def run(convo, msg):
    """Handle one message and wait for the relay it starts."""
    async def go():
        await convo.handle(msg)
        others = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        await asyncio.gather(*others)
    asyncio.run(go())


def body(m):
    return m.get("text", {}).get("body") or m.get("interactive", {}).get("body", {}).get("text")


# ------------------------------------------------------------ webhook

def test_verify_challenge(client):
    q = {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"}
    assert client.get("/api/webhooks/whatsapp", params=q).text == "42"
    assert client.get("/api/webhooks/whatsapp", params={**q, "hub.verify_token": "nope"}).status_code == 403


def test_rejects_bad_or_missing_signature(client, monkeypatch):
    assert post(client, text("hi"), secret="wrong").status_code == 401
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "")
    assert post(client, text("hi")).status_code == 401  # fails closed when unconfigured


def test_each_message_reaches_the_conversation_once(client, convo, monkeypatch):
    got = []

    async def fake(msg):
        got.append(msg)

    monkeypatch.setattr(convo, "handle", fake)
    msg = text("test the button")
    post(client, msg)
    post(client, msg)  # Meta retry, same id
    assert [m.text for m in got] == ["test the button"]


def test_button_tap_is_parsed(client, convo, monkeypatch):
    got = []

    async def fake(msg):
        got.append(msg)

    monkeypatch.setattr(convo, "handle", fake)
    tap = {"from": PHONE, "id": "wamid.tap", "type": "interactive",
           "interactive": {"type": "button_reply", "button_reply": {"id": "approve", "title": "Looks good, publish"}}}
    post(client, inbound(tap))
    assert got[0].button == "approve"


def test_closed_window_sends_template(client, sent):
    status = {"id": "wamid.out", "status": "failed", "recipient_id": PHONE, "errors": [{"code": 131047}]}
    post(client, inbound(status=status))
    assert sent == [{"messaging_product": "whatsapp", "to": PHONE, "type": "template",
                     "template": {"name": "twigs_update", "language": {"code": "en"}}}]


def test_delivery_statuses_are_ignored(client, sent):
    post(client, inbound(status={"id": "wamid.out", "status": "delivered", "recipient_id": PHONE}))
    assert sent == []


# ------------------------------------------------------------ linking

def test_unlinked_number_is_told_how_to_link(client, sent):
    post(client, text("make the button green"))
    assert body(sent[0]) == f"Hi! To use Twigs here, open {APP}/connect and tap Connect WhatsApp."


def test_link_by_code(client, sent, db):
    me = {"x-test-user": ME}
    assert client.get("/api/whatsapp", headers=me).json()["connected"] is False
    got = client.post("/api/whatsapp/link", headers=me).json()
    assert got["minutes"] == 10 and got["number"] == "+918178465273"
    assert got["open_url"] == f"https://wa.me/918178465273?text={got['code']}"

    post(client, text(f"please link {got['code'].lower()}"))  # "PLEASE" looks like a code too
    assert body(sent[-1]).startswith(f"Linked to {ME}")
    status = client.get("/api/whatsapp", headers=me).json()
    assert status["connected"] is True and status["phone"] == "+91 •••• 9999"
    assert db.claim_link_code(got["code"], "whatsapp", "910000000000") is None  # single use


def test_expired_code_does_not_link(client, sent, db):
    db.add_link_code(ME, "ABCDEF", 0)
    post(client, text("ABCDEF"))
    assert db.chat_user("whatsapp", PHONE) is None
    assert body(sent[-1]).startswith("Hi! To use Twigs here")


def test_new_number_replaces_old_one_and_disconnect(client, sent, db):
    link(client, sent, phone="911111111111")
    link(client, sent, phone="912222222222")
    assert db.chat_user("whatsapp", "911111111111") is None
    assert db.chat_user("whatsapp", "912222222222") == ME
    client.post("/api/whatsapp/disconnect", headers={"x-test-user": ME})
    assert db.chat_user("whatsapp", "912222222222") is None


def test_account_endpoints_need_sign_in(client):
    assert client.get("/api/whatsapp").status_code == 401
    assert client.post("/api/whatsapp/link").status_code == 401


# ------------------------------------------------------------ the agent, through WhatsApp

def linked(db):
    db.add_link_code(ME, "ABCDEF", 10)
    db.claim_link_code("ABCDEF", "whatsapp", PHONE)


def test_first_message_starts_a_chat_and_relays_the_preview(convo, db, sent):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "make the signup button say Start free trial"))

    assert convo.chats.said == ["make the signup button say Start free trial"]
    assert db.current_chat("whatsapp", PHONE)["id"] == "c0ffee00"
    assert body(sent[0]).startswith("On it, working on Signup demo")
    assert body(sent[1]) == f"Follow along in the app: {APP}/home/demo/make-the-signup-button-say-start-free-trial-c0ffee00"
    images = [m for m in sent if m.get("type") == "image"]
    assert [m["image"]["caption"] for m in images] == ["Before", "After: Button says Start free trial"]
    assert sum(1 for m in sent if m.get("upload")) == 2  # screenshots uploaded, never linked publicly
    last = sent[-1]
    assert body(last) == "Here's the new button. Does it look right?"
    assert [b["reply"]["id"] for b in last["interactive"]["action"]["buttons"]] == ["approve", "tweak", "new"]


def test_approve_sends_the_same_message_as_the_web_and_relays_the_live_link(convo, db, sent):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "change the button"))
    sent.clear()

    convo.chats.turn = [LIVE]
    run(convo, Message("whatsapp", PHONE, "Looks good, publish", button="approve"))
    assert convo.chats.said[-1] == APPROVE
    assert body(sent[-1]) == ("It's live on its own link. Your real site hasn't changed."
                              "\n\nLive preview: https://demo-git-le-c0ffee00.vercel.app")
    assert [b["reply"]["id"] for b in sent[-1]["interactive"]["action"]["buttons"]] == ["merge", "start", "new"]  # next: the real site, or the A/B test


def test_a_store_publish_is_already_on_the_real_site(convo, db, sent):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "change the button"))
    convo.chats.turn = [{"type": "assistant", "content": [
        tool("publish", {"kind": "live", "site": "shopify", "live_url": "https://demo.myshopify.com/", "state": "ready"}),
        {"type": "text", "text": "It's on your store."}]}]
    run(convo, Message("whatsapp", PHONE, "Looks good, publish", button="approve"))
    assert body(sent[-1]) == "It's on your store.\n\nOn your real site: https://demo.myshopify.com/"
    assert [b["reply"]["id"] for b in sent[-1]["interactive"]["action"]["buttons"]] == ["start", "new"]  # nothing to merge


def test_follow_up_text_continues_the_same_chat(convo, db, sent):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "change the button"))
    convo.chats.turn = [says("Done, it's green now.")]
    run(convo, Message("whatsapp", PHONE, "make it green"))
    assert convo.chats.said == ["change the button", "make it green"]
    assert body(sent[-1]) == "Done, it's green now."


def test_new_change_button_starts_fresh(convo, db, sent):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "change the button"))
    run(convo, Message("whatsapp", PHONE, "New change", button="new"))
    assert db.current_chat("whatsapp", PHONE) is None
    assert body(sent[-1]).startswith("Okay. What's the next change")


def test_permission_requests_become_buttons(convo, db, oc, sent):
    linked(db)
    oc.perms = [{"id": "per_1", "action": "bash", "resources": ["npm install"]}]
    convo.chats.turn = [says("Installed.")]
    run(convo, Message("whatsapp", PHONE, "add a package"))
    ask = next(m for m in sent if "Allow it?" in (body(m) or ""))
    assert [b["reply"]["id"] for b in ask["interactive"]["action"]["buttons"]] == ["perm:per_1:once", "perm:per_1:reject"]

    run(convo, Message("whatsapp", PHONE, "Allow", button="perm:per_1:once"))
    assert oc.replies == [("per_1", "once")]


def test_without_a_project_the_bot_points_to_the_app(convo, db, sent, tmp_path):
    empty = DB(tmp_path / "empty.db")
    convo.db = convo.chats.db = empty
    empty.add_link_code(ME, "ABCDEF", 10)
    empty.claim_link_code("ABCDEF", "whatsapp", PHONE)
    run(convo, Message("whatsapp", PHONE, "change the button"))
    assert body(sent[-1]) == f"Add your site first: {APP}/new"


def test_a_failed_publish_comes_back_as_plain_text(convo, db, sent):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "change the button"))
    convo.chats.turn = [{"type": "assistant", "content": [
        {"type": "tool", "name": "laughing-engine_publish", "state": {"status": "error", "error": "connect GitHub first"}},
        {"type": "text", "text": "Connect GitHub in the app, then I can put it live."},
    ]}]
    run(convo, Message("whatsapp", PHONE, "Looks good, publish", button="approve"))
    assert sent[-1] == {"messaging_product": "whatsapp", "to": PHONE, "type": "text",
                        "text": {"body": "Connect GitHub in the app, then I can put it live."}}


def test_a_newly_added_project_is_used_for_the_next_change(convo, db, sent, tmp_path):
    linked(db)
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "change the button"))  # a chat in the seed project
    with db.connect() as conn:  # the user adds their own repo afterwards
        conn.execute("insert into projects (slug, title, repo_url, directory, created_by, created_at) "
                     "values ('mine', 'My site', 'https://github.com/me/site.git', '/tmp/mine', ?, datetime('now', '+1 minute'))", (ME,))
    run(convo, Message("whatsapp", PHONE, "New change", button="new"))
    assert convo.pick_project(ME)["slug"] == "mine"


def test_the_agents_question_becomes_buttons_after_what_it_showed(convo, db, oc, sent):
    linked(db)
    oc.questions = [{"id": "frm_1", "fields": [{"key": "colour", "title": "Which colour?", "custom": False,
                                                "options": [{"value": "green", "label": "Green"}, {"value": "blue", "label": "Blue"}]}]}]
    convo.chats.turn = [PREVIEW]
    run(convo, Message("whatsapp", PHONE, "make the button pop"))
    q = next(m for m in sent if body(m) == "Which colour?")
    assert sent.index(q) > max(i for i, m in enumerate(sent) if m.get("type") == "image")  # preview first, then the question
    assert [(b["reply"]["id"], b["reply"]["title"]) for b in q["interactive"]["action"]["buttons"]] == [("q:0", "Green"), ("q:1", "Blue")]

    run(convo, Message("whatsapp", PHONE, "Blue", button="q:1"))
    assert oc.answers == [("frm_1", {"colour": "blue"})]
    assert convo.chats.said == ["make the button pop"]  # an answer is not a new message to the agent


def test_many_options_become_a_list_and_free_text_answers(convo, db, oc, sent):
    linked(db)
    opts = [{"value": f"v{i}", "label": f"Option {i}"} for i in range(5)]
    oc.questions = [{"id": "frm_2", "fields": [{"key": "pick", "title": "Pick one", "custom": True, "options": opts}]}]
    convo.chats.turn = [says("ok")]
    run(convo, Message("whatsapp", PHONE, "test the headline"))
    lst = next(m for m in sent if m.get("interactive", {}).get("type") == "list")
    assert len(lst["interactive"]["action"]["sections"][0]["rows"]) == 5
    run(convo, Message("whatsapp", PHONE, "something else entirely"))
    assert oc.answers == [("frm_2", {"pick": "something else entirely"})]


def test_results_come_back_as_a_summary_with_next_steps(convo, db, sent):
    linked(db)
    convo.chats.turn = [{"type": "assistant", "content": [
        tool("show_results", {"kind": "results", "sentence": "The new version is ahead.", "chance_to_win": 0.98,
                              "now": {"visitors": 400, "conversions": 40, "rate": 0.10},
                              "new": {"visitors": 400, "conversions": 67, "rate": 0.1675}}),
        {"type": "text", "text": "Here's where the test stands."},
    ]}]
    run(convo, Message("whatsapp", PHONE, "how is it going?"))
    assert body(sent[-1]) == ("Here's where the test stands.\n\nThe new version is ahead.\n"
                              "Current version: 10% (40 of 400)\nNew version: 17% (67 of 400)\nChance the new version wins: 98%")
    assert [b["reply"]["id"] for b in sent[-1]["interactive"]["action"]["buttons"]] == ["ship", "more", "new"]
    run(convo, Message("whatsapp", PHONE, "Ship the winner", button="ship"))
    assert convo.chats.said[-1] == "Ship the winner."
