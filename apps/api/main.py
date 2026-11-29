import asyncio
import hashlib
import hmac
import os
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI

import auth
import chat
import github
import mcp_server
import settings
import shopify
import vercel
import wordpress
import workspace
from channels import discord, slack, whatsapp
from conversation import Conversation
from db import DB
import flagsmith_dashboard
from experiment_tools import ExperimentTools
from flagsmith_client import Flagsmith
from opencode_client import Opencode
from tools import Tools
from watcher import Activity, Bus, Watcher

config = settings.load()
db = DB(config.data_dir / "app.db")
oc = Opencode(config.opencode_url, config.opencode_password)
current_user = auth.current_user_dependency(config)
gh = github.GitHub(config, db)
shop = shopify.Shopify(config, db)
wp = wordpress.WordPress(config, db)
vc = vercel.Vercel(config, db)
dev = workspace.DevServers(config.data_dir / "devlogs")
tools = Tools(config, db, gh, dev, [shop, wp], vc)
fs = Flagsmith(config.flagsmith_api_key, config.flagsmith_project_id) if config.flagsmith_api_key and config.flagsmith_project_id else None
experiments = ExperimentTools(db, fs)
bus = Bus()
experiments.activity = tools.activity = Activity(db, bus)  # both say what they do in the background
watcher = Watcher(db, bus, experiments, tools)

# opencode calls our MCP endpoint from the same machine; the key keeps anyone else out.
MCP_KEY = hmac.new(config.session_secret.encode(), b"laughing-engine-mcp", hashlib.sha256).hexdigest()
MCP_URL = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/") + "/mcp"

if config.seed_repo:
    name = re.sub(r"\.git$", "", config.seed_repo.rstrip("/").split("/")[-1])
    slug = re.sub(r"[^a-z0-9-]", "-", name.lower())
    db.add_project(slug, name, config.seed_repo, str(config.workspaces_dir / slug), "seed")
# Projects follow WORKSPACES_DIR; their clone is made again there on first use. Existing chats keep their folders.
for p in db.projects():
    want = str(config.workspaces_dir / p["slug"])
    if p["directory"] != want:
        db.move_project(p["slug"], want)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    watching = asyncio.create_task(watcher.run())  # refreshes tests and live links, pushes what changed
    yield
    watching.cancel()
    dev.stop_all()  # don't leave the projects' dev servers running


app = FastAPI(title="Twig API", lifespan=lifespan)
# The browser only talks to Next.js, which forwards /auth/* and /api/* here,
# so everything is same-origin and no CORS is needed. /mcp is only called by opencode.
app.include_router(auth.build_router(config))
app.include_router(github.build_router(config, db, gh, current_user, vc))
app.include_router(vercel.build_router(config, db, vc, current_user))
app.include_router(shopify.build_router(config, db, shop, current_user))
app.include_router(wordpress.build_router(config, db, wp, current_user))
chats = chat.Chats(config, db, oc, gh, config.opencode_model, MCP_URL, MCP_KEY, [shop, wp])
app.include_router(chat.build_router(config, db, oc, tools, current_user, chats, bus, experiments))
# Flagsmith's own dashboard, read-only for anyone with a link (/project/..., its files, and the /api/v1 gate)
app.include_router(flagsmith_dashboard.build_router(config.flagsmith_api_key))
app.include_router(mcp_server.build_router(MCP_KEY, tools.mcp_tools() + experiments.mcp_tools()))
# Meta calls the webhook (it checks its own signature); /api/whatsapp/* uses the session.
APP_URL = next((u for u in config.public_urls if u.startswith("https://")), config.public_urls[0])
conversation = Conversation(db, chats, oc, tools, APP_URL)
app.include_router(whatsapp.build_router(db, current_user, conversation))
app.include_router(slack.build_router(config, db, current_user, conversation))  # Slack signs its own webhooks too
app.include_router(discord.build_router(config, db, current_user, conversation))  # and Discord, with Ed25519


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
