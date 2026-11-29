"""The one handoff point: every chat channel delivers messages here.

A linked WhatsApp number (or Slack user) is just another window onto the same chats as the web: a message
starts or continues a chat (chat.Chats), the agent decides what to do, and when its turn ends
we relay what it said plus its cards (preview screenshots, the live link). No stage machine:
buttons only send the same plain messages the web's buttons send.
"""

import asyncio
import logging
import re

from fastapi import HTTPException

from channels import Message, discord, slack, whatsapp
import present
from chat import Chats, to_message
from db import DB
from opencode_client import Opencode
from tools import Tools, chat_slug

log = logging.getLogger(__name__)
CODE = re.compile(r"\b[A-HJ-NP-Z2-9]{6}\b")  # same alphabet as whatsapp.CODE_ALPHABET
# each channel's outbox: send(to, text, buttons=), send_list(to, text, rows), send_image_file(to, path, caption)
OUTBOX = {"whatsapp": whatsapp, "slack": slack, "discord": discord}
CONNECT = {"whatsapp": "tap Connect WhatsApp", "slack": "click Add to Slack", "discord": "click Add to Discord"}
APPROVE = "Looks good, publish it."  # what the web's approve button sends
POLL_SECONDS = 3
WATCH_MINUTES = 15
AFTER_PREVIEW = [("approve", "Looks good, publish"), ("tweak", "Change something"), ("new", "New change")]
MERGE = "Put it on my real site."  # what the web's merge button sends
AFTER_LIVE = [("merge", "Put on real site"), ("start", "Start the test"), ("new", "New change")]
AFTER_SITE_LIVE = [("start", "Start the test"), ("new", "New change")]  # a store or site: publishing put it there already
AFTER_MERGED = [("new", "New change")]
AFTER_RESULTS = [("ship", "Ship the winner"), ("more", "More visitors"), ("new", "New change")]
AFTER_SHIPPED = [("new", "New change")]
# buttons that just send the agent a plain message, like typing it; the agent decides what to do
SAYS = {"approve": APPROVE, "merge": MERGE, "start": "Start the test.", "ship": "Ship the winner.", "more": "Send more visitors."}


class Conversation:
    def __init__(self, db: DB, chats: Chats, oc: Opencode, tools: Tools, app_url: str):
        self.db, self.chats, self.oc, self.tools, self.app_url = db, chats, oc, tools, app_url
        self.watching: set[str] = set()  # chat ids with a relay running
        # chat id -> the agent's open question: form id, field key, option values, whether free text is ok
        self.pending: dict[str, dict] = {}

    # `to` is (channel, the channel's own id for the person), so a reply goes back the way it came
    async def send(self, to: tuple[str, str], text: str, buttons=()):
        return await OUTBOX[to[0]].send(to[1], text, buttons=list(buttons))

    async def send_list(self, to: tuple[str, str], text: str, rows):
        return await OUTBOX[to[0]].send_list(to[1], text, rows)

    async def send_image(self, to: tuple[str, str], path, caption: str):
        return await OUTBOX[to[0]].send_image_file(to[1], path, caption)

    async def handle(self, msg: Message) -> None:
        to = (msg.channel, msg.user)
        user = self.db.chat_user(msg.channel, msg.user)
        if not user:
            await self.link(msg)
            return

        text = msg.text
        if msg.button == "new":
            self.db.set_current_chat(msg.channel, msg.user, None)
            await self.send(to, "Okay. What's the next change you want to test?")
            return
        if msg.button == "tweak":
            await self.send(to, "Tell me what to change.")
            return
        if msg.button and msg.button.startswith("perm:"):
            _, request_id, decision = msg.button.split(":", 2)
            chat = self.db.current_chat(msg.channel, msg.user)
            if chat:
                await self.oc.reply_permission(chat["session_id"], request_id, decision)
            return
        if await self.answer(msg):
            return
        text = SAYS.get(msg.button or "", text)
        if not text:
            await self.send(to, "I can only read text for now.")
            return

        chat = self.db.current_chat(msg.channel, msg.user)
        try:
            seen = {m["id"] for m in await self.oc.messages(chat["session_id"])} if chat else set()
            if chat:
                await self.chats.say(chat, text)
            else:
                project = self.pick_project(user)
                if not project:
                    await self.send(to, f"Add your site first: {self.app_url}/new")
                    return
                await self.send(to, f"On it, working on {project['title']}. I'll send a preview here.")
                chat = await self.chats.start(project, user, text)
                self.db.set_current_chat(msg.channel, msg.user, chat["id"])
                await self.send(to, f"Follow along in the app: {self.app_url}/home/{project['slug']}/{chat_slug(chat)}")
        except HTTPException as err:
            await self.send(to, f"That didn't work: {err.detail}")
            return
        if chat["id"] not in self.watching:
            asyncio.create_task(self.relay(to, chat, seen))

    async def answer(self, msg: Message) -> bool:
        """If the agent is waiting on a question in this chat, take this message as the answer."""
        to = (msg.channel, msg.user)
        chat = self.db.current_chat(msg.channel, msg.user)
        q = chat and self.pending.get(chat["id"])
        if not q:
            return False
        if (msg.button or "").startswith("q:"):
            value = q["values"][int(msg.button[2:])]
        elif msg.text and not msg.button and (q["custom"] or not q["values"]):
            value = msg.text
        else:
            await self.send(to, "Please pick one of the options above first.")
            return True
        self.pending.pop(chat["id"])
        await self.chats.wire_agent(chat)  # the agent may call our tools right after the answer
        await self.oc.reply_form(chat["session_id"], q["form"], {q["key"]: value})
        return True

    async def link(self, msg: Message) -> None:
        to = (msg.channel, msg.user)
        # ordinary words can look like codes ("PLEASE"), so try each candidate
        email = next((e for c in CODE.findall(msg.text.upper()) if (e := self.db.claim_link_code(c, msg.channel, msg.user))), None)
        if email:
            await self.send(to, f"Linked to {email}. Tell me what you want to test on your site.")
        else:
            await self.send(to, f"Hi! To use Twigs here, open {self.app_url}/connect and {CONNECT.get(msg.channel, 'connect this app')}.")

    def pick_project(self, user: str) -> dict | None:
        # shortcut: the project added or worked in most recently; let the user pick when that guesses wrong
        def last_touched(p: dict) -> str:
            chats = self.db.chats(p["slug"], user)
            return max(p["created_at"], chats[0]["updated_at"] if chats else "")
        return max(self.db.projects(user), key=last_touched, default=None)

    async def relay(self, to: tuple[str, str], chat: dict, seen: set[str]) -> None:
        """Wait for the agent's turn to end, then send what it said and showed. One relay per chat."""
        self.watching.add(chat["id"])
        asked: set[str] = set()
        try:
            for _ in range(WATCH_MINUTES * 60 // max(POLL_SECONDS, 1) or 1):
                await asyncio.sleep(POLL_SECONDS)
                for req in await self.oc.permission_requests(chat["session_id"]):
                    if req["id"] not in asked:
                        asked.add(req["id"])
                        await self.send(to, f"{present.permission(req)['message']} Allow it?",
                                        buttons=[(f"perm:{req['id']}:once", "Allow"), (f"perm:{req['id']}:reject", "Reject")])
                raw = await self.oc.messages(chat["session_id"])
                forms = [f for f in await self.oc.forms(chat["session_id"]) if f["id"] not in asked]
                if forms:
                    # send what the agent showed so far first, so a preview arrives before the question about it
                    await self.deliver(to, chat, [x for x in (to_message(m) for m in raw if m["id"] not in seen) if x], closing=False)
                    seen |= {m["id"] for m in raw}
                    for form in forms:
                        asked.add(form["id"])
                        await self.ask(to, chat, form)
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

    async def ask(self, to: tuple[str, str], chat: dict, form: dict) -> None:
        """The agent's question (opencode's question tool) as buttons, a pick-list, or a typed answer."""
        fields = form.get("fields") or []
        if len(fields) != 1 or fields[0].get("type") in ("multiselect", "array"):  # several parts or several picks: the app does it better
            project = self.db.project(chat["project"])
            await self.send(to, f"The assistant has a question with several parts. Answer it here: "
                                f"{self.app_url}/home/{project['slug']}/{chat_slug(chat)}")
            return
        f = fields[0]
        options = f.get("options") or []
        self.pending[chat["id"]] = {"form": form["id"], "key": f["key"], "values": [o["value"] for o in options], "custom": bool(f.get("custom"))}
        body = "\n".join(x for x in (f.get("title") or "The assistant asks:", f.get("description")) if x)
        if not options:
            await self.send(to, body + "\n\nType your answer.")
        elif len(options) <= 3:
            await self.send(to, body + ("\n\nOr type your own answer." if f.get("custom") else ""),
                            buttons=[(f"q:{i}", o.get("label") or o["value"]) for i, o in enumerate(options)])
        else:
            await self.send_list(to, body + ("\n\nOr type your own answer." if f.get("custom") else ""),
                                     [(f"q:{i}", o.get("label") or o["value"], o.get("description") or "") for i, o in enumerate(options)])

    async def deliver(self, to: tuple[str, str], chat: dict, msgs: list[dict], closing: bool = True) -> None:
        """Send the agent's text and cards. closing=False: more is coming (a question), so no next-step buttons."""
        bot = [m for m in msgs if m["who"] == "bot"]
        text = "\n\n".join(m["text"] for m in bot if m["text"]) or next((m["error"] for m in bot if m.get("error")), "")
        cards = [c for m in bot for c in m.get("cards", []) if not c.get("error")]  # a failed tool is just text
        last = lambda kind: next((c for c in reversed(cards) if c["kind"] == kind), None)  # noqa: E731
        preview, live, results, merged = last("preview"), last("live"), last("results"), last("merged")

        if preview and preview.get("shots"):
            for side in ("before", "after"):
                path = self.tools.shot_file(chat["id"], preview["shots"][side]["mobile"].rsplit("/", 1)[1])
                if path:
                    await self.send_image(to, path, "Before" if side == "before" else f"After: {preview.get('summary', '')}".strip(": "))
        if preview and preview.get("preview_url") and closing:  # a store or site's own page showing this chat's change
            text += f"\n\nOpen the preview: {preview['preview_url']}"
        if live and live.get("live_url"):
            text += f"\n\n{'On your real site' if live.get('site') else 'Live preview'}: {live['live_url']}"
        if merged and merged.get("site_url"):
            text += f"\n\nYour real site: {merged['site_url']}"
        if results:
            text += "\n\n" + results_summary(results)
        text = text.strip()
        # the next step follows the newest card
        newest = next((c["kind"] for c in reversed(cards) if c["kind"] in ("preview", "live", "results", "shipped", "merged")), None)
        buttons = {"preview": AFTER_PREVIEW, "live": AFTER_SITE_LIVE if live and live.get("site") else AFTER_LIVE,
                   "results": AFTER_RESULTS, "shipped": AFTER_SHIPPED,
                   "merged": AFTER_MERGED}.get(newest) if closing else None
        if buttons:
            await self.send(to, (text or "What next?")[:1024], buttons=buttons)
        elif text or closing:
            await self.send(to, (text or "Done.")[:4096])
        if closing and live and not live.get("live_url") and live.get("state") not in ("failed", None) and live.get("pushed"):
            asyncio.create_task(self.send_link_when_ready(to, chat))

    async def send_link_when_ready(self, to: tuple[str, str], chat: dict) -> None:
        live = await self.tools.live(chat["id"], wait=300)
        if live.get("live_url"):
            await self.send(to, f"Your preview link is ready: {live['live_url']}")


def results_summary(r: dict) -> str:
    """The results card in a few lines: the sentence, both rates, the chance the new version wins."""
    def pct(x):
        return "–" if x is None else f"{x * 100 if abs(x) <= 1 else x:.0f}%"

    def side(name, d):
        d = d or {}
        return f"{name}: {pct(d.get('rate'))} ({d.get('conversions', 0)} of {d.get('visitors', 0)})"

    lines = [r.get("sentence") or "Results so far:", side("Current version", r.get("now")), side("New version", r.get("new"))]
    if r.get("chance_to_win") is not None:
        lines.append(f"Chance the new version wins: {pct(r['chance_to_win'])}")
    return "\n".join(lines)
