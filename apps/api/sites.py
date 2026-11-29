"""What Shopify and WordPress share: a site's live theme kept as a git repo.

A site connector (shopify.Shopify, wordpress.WordPress) gives chats and the agent's tools:
  owns(project)                          is this project one of mine?
  NOTES                                  extra rules for the agent in this kind of project
  sync_base(project, user)               refresh the base folder from the live theme (branch "live")
  preview_urls(chat, project, path, q)   push the chat's changes to a private copy; {"before", "after", "password"}
  publish(chat, project, message)        push the chat's changes to the live theme; a "live" card
A chat branches from "live" like a GitHub chat branches from origin, so the agent just edits files.
"""

from pathlib import Path

import workspace as ws

BASE_BRANCH = "live"


class NotConnected(Exception):
    """No usable connection to this site (never connected, or it expired)."""


class SiteError(Exception):
    pass


async def snapshot(base: Path, files: dict[str, bytes], message: str) -> None:
    """Make base a git copy of these files on branch "live", committing only if something changed."""
    if not (base / ".git").exists():
        base.mkdir(parents=True, exist_ok=True)
        await ws.git(base, "init", "--quiet", "-b", BASE_BRANCH)
        await ws.git(base, "config", "user.name", "Twigs")
        await ws.git(base, "config", "user.email", "twigs@vertexfold.com")
    for old in (await ws.git(base, "ls-files")).splitlines():
        if old and old not in files:
            (base / old).unlink(missing_ok=True)
    for name, raw in files.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    await ws.git(base, "add", "-A")
    if await ws.git(base, "status", "--porcelain"):
        await ws.git(base, "commit", "--quiet", "-m", message)


async def changed(folder: Path) -> list[str]:
    """Files this chat added, edited or deleted since it branched from the live theme."""
    await ws.git(folder, "add", "-A")
    start = await ws.git(folder, "merge-base", "HEAD", BASE_BRANCH)
    return (await ws.git(folder, "diff", "--cached", "--name-only", "--no-renames", start)).splitlines()


async def record(folder: Path, message: str) -> None:
    """Commit what was published in the chat's own branch, so later changes diff from there."""
    if await ws.git(folder, "status", "--porcelain"):
        await ws.git(folder, "add", "-A")
    await ws.git(folder, "-c", "user.name=Twigs", "-c", "user.email=twigs@vertexfold.com", "commit", "--quiet",
                 "--allow-empty", "-m", message)
