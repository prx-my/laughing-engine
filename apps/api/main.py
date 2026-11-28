import re

from fastapi import FastAPI

import auth
import chat
import github
import settings
from db import DB
from opencode_client import Opencode

config = settings.load()
db = DB(config.data_dir / "app.db")
oc = Opencode(config.opencode_url, config.opencode_password)
current_user = auth.current_user_dependency(config)
gh = github.GitHub(config, db)

if config.seed_repo:
    name = re.sub(r"\.git$", "", config.seed_repo.rstrip("/").split("/")[-1])
    slug = re.sub(r"[^a-z0-9-]", "-", name.lower())
    db.add_project(slug, name, config.seed_repo, str(config.workspaces_dir / slug), "seed")

app = FastAPI(title="Laughing Engine API")
# The browser only talks to Next.js, which forwards /auth/* and /api/* here,
# so everything is same-origin and no CORS is needed.
app.include_router(auth.build_router(config))
app.include_router(github.build_router(config, db, gh, current_user))
app.include_router(chat.build_router(db, oc, gh, current_user, config.opencode_model))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
