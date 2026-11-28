"""The one handoff point: every chat channel delivers messages here.

A linked WhatsApp number is just another window onto the same chats as the web: a message
starts or continues a chat (chat.Chats), the agent decides what to do, and when its turn ends
we relay what it said plus its cards (preview screenshots, the live link). No stage machine:
buttons only send the same plain messages the web's buttons send.
"""

import asyncio
import logging
import re

from fastapi import HTTPException

from channels import Message, whatsapp
from chat import Chats, to_message
from db import DB
from opencode_client import Opencode
from tools import Tools, chat_slug

log = logging.getLogger(__name__)
CODE = re.compile(r"\b[A-HJ-NP-Z2-9]{6}\b")  # same alphabet as whatsapp.CODE_ALPHABET
APPROVE = "Looks good, publish it."  # what the web's approve button sends
POLL_SECONDS = 3
WATCH_MINUTES = 15
AFTER_PREVIEW = [("approve", "Looks good, publish"), ("tweak", "Change something")]
AFTER_LIVE = [("new", "New change")]


class Conversation:
    def __init__(self, db: DB, chats: Chats, oc: Opencode, tools: Tools, app_url: str):
        self.db, self.chats, self.oc, self.tools, self.app_url = db, chats, oc, tools, app_url
        self.watching: set[str] = set()  # chat ids with a relay running
        self.send = whatsapp.send

    async def handle(self, msg: Message) -> None:
        user = self.db.chat_user(msg.channel, msg.user)
        if not user:
            await self.link(msg)
            return

        text = msg.text
        if msg.button == "new":
            self.db.set_current_chat(msg.channel, msg.user, None)
            await self.send(msg.user, "Okay. What's the next change you want to test?")
            return
        if msg.button == "tweak":
            await self.send(msg.user, "Tell me what to change.")
            return
        if msg.button and msg.button.startswith("perm:"):
            _, request_id, decision = msg.button.split(":", 2)
            chat = self.db.current_chat(msg.channel, msg.user)
            if chat:
                await self.oc.reply_permission(chat["session_id"], request_id, decision)
            return
        if msg.button == "approve":
            text = APPROVE
        if not text:
            await self.send(msg.user, "I can only read text for now.")
            return

        chat = self.db.current_chat(msg.channel, msg.user)
        try:
            seen = {m["id"] for m in await self.oc.messages(chat["session_id"])} if chat else set()
            if chat:
                await self.chats.say(chat, text)
            else:
                project = self.pick_project(user)
                if not project:
                    await self.send(msg.user, f"Add your site first: {self.app_url}/new")
                    return
                await self.send(msg.user, f"On it, working on {project['title']}. I'll send a preview here.")
                chat = await self.chats.start(project, user, text)
                self.db.set_current_chat(msg.channel, msg.user, chat["id"])
                await self.send(msg.user, f"Follow along in the app: {self.app_url}/p/{project['slug']}/{chat_slug(chat)}")
        except HTTPException as err:
            await self.send(msg.user, f"That didn't work: {err.detail}")
            return
        if chat["id"] not in self.watching:
            asyncio.create_task(self.relay(msg.user, chat, seen))

    async def link(self, msg: Message) -> None:
        # ordinary words can look like codes ("PLEASE"), so try each candidate
        email = next((e for c in CODE.findall(msg.text.upper()) if (e := self.db.claim_link_code(c, msg.channel, msg.user))), None)
        if email:
            await self.send(msg.user, f"Linked to {email}. Tell me what you want to test on your site.")
        else:
            await self.send(msg.user, f"Hi! To use Twigs here, open {self.app_url}/connect and tap Connect WhatsApp.")

    def pick_project(self, user: str) -> dict | None:
        # shortcut: the project of the user's latest chat, else their newest project; let them pick when that guesses wrong
        projects = self.db.projects(user)
        latest = max(((c["updated_at"], p) for p in projects for c in self.db.chats(p["slug"], user)[:1]), default=None, key=lambda x: x[0])
        return latest[1] if latest else (projects[-1] if projects else None)

    async def relay(self, to: str, chat: dict, seen: set[str]) -> None:
        """Wait for the agent's turn to end, then send what it said and showed. One relay per chat."""
        self.watching.add(chat["id"])
        asked: set[str] = set()
        try:
            for _ in range(WATCH_MINUTES * 60 // max(POLL_SECONDS, 1) or 1):
                await asyncio.sleep(POLL_SECONDS)
                for req in await self.oc.permission_requests(chat["session_id"]):
                    if req["id"] not in asked:
                        asked.add(req["id"])
                        what = f"{req.get('action')} {' '.join(req.get('resources') or [])}".strip()
                        await self.send(to, f"The assistant wants to: {what}. Allow it?",
                                        buttons=[(f"perm:{req['id']}:once", "Allow"), (f"perm:{req['id']}:reject", "Reject")])
                raw = await self.oc.messages(chat["session_id"])
                last = next((m for m in reversed(raw) if m.get("type") in ("user", "idle")), None)
                if last and last.get("type") == "idle" and last["id"] not in seen:
                    await self.deliver(to, chat, [x for x in (to_message(m) for m in raw if m["id"] not in seen) if x])
                    return
            await self.send(to, "This is taking longer than usual. I'll keep working; check the app for progress.")
        except Exception:
            log.exception("relay failed for chat %s", chat["id"])
            await self.send(to, "I lost track of this change. Check the app, or send your message again.")
        finally:
            self.watching.discard(chat["id"])

    async def deliver(self, to: str, chat: dict, msgs: list[dict]) -> None:
        bot = [m for m in msgs if m["who"] == "bot"]
        text = "\n\n".join(m["text"] for m in bot if m["text"]) or next((f"Something went wrong: {m['error']}" for m in bot if m.get("error")), "Done.")
        cards = [c for m in bot for c in m.get("cards", [])]
        preview = next((c for c in reversed(cards) if c["kind"] == "preview" and c.get("shots")), None)
        live = next((c for c in reversed(cards) if c["kind"] == "live" and not c.get("error")), None)  # a failed publish is just text

        if live:
            link = live.get("live_url")
            await self.send(to, (text + (f"\n\nLive preview: {link}" if link else ""))[:1024], buttons=AFTER_LIVE)
            if not link and live.get("state") not in ("failed", None) and live.get("branch"):
                asyncio.create_task(self.send_link_when_ready(to, chat))
        elif preview:
            for side in ("before", "after"):
                path = self.tools.shot_file(chat["id"], preview["shots"][side]["mobile"].rsplit("/", 1)[1])
                if path:
                    await whatsapp.send_image_file(to, path, "Before" if side == "before" else f"After: {preview.get('summary', '')}".strip(": "))
            await self.send(to, text[:1024], buttons=AFTER_PREVIEW)
        else:
            await self.send(to, text[:4096])

    async def send_link_when_ready(self, to: str, chat: dict) -> None:
        live = await self.tools.live(chat["id"], wait=300)
        if live.get("live_url"):
            await self.send(to, f"Your preview link is ready: {live['live_url']}")
