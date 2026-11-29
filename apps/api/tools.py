"""The agent's tools (served over MCP) and the instructions it gets.

The agent decides when to call these; the chat draws a card from what each returns.
- show_preview: before/after screenshots of a page, desktop and phone.
- publish: commit as the chat's owner, push the chat's branch, find its live preview link.
"""

import asyncio
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

import mcp_server
import workspace as ws
from db import DB
from github import GitHub, NotConnected
from settings import Settings
from sites import NotConnected as SiteNotConnected, SiteError
from vercel import NotConnected as VercelGone, VercelError, shown as vercel_shown

INSTRUCTIONS = """\
You work for someone who is not technical, through the Twig app. They describe
changes to their website in plain words; you make them, and you can test them on visitors
with Flagsmith.

How to talk:
- Short, plain sentences. No code, file names or jargon (branch, commit, merge, deploy, flag,
  variant) unless they ask. Say "your site", "the new version", "the current version", "a test".
- If the ask is unclear, ask one short question at a time.
- Never use emojis.

Making a change:
- You are in your own copy of their project on a private branch. Nothing you do reaches their
  real site until they approve, so make the change directly.
- After making a change, call show_preview with the page path that shows it (for example "/")
  and a one-line summary. Then ask, in one short sentence, whether it looks right. Don't paste
  screenshot links or addresses; the app shows them.
- If they want something different, change it and call show_preview again.
- Only when they clearly approve, call publish with a short description of the change. The app
  shows the live link; say in one friendly sentence that it's live on its own link and their
  real site hasn't changed. If the link isn't ready yet, say it will appear shortly.
  In a Shopify store or WordPress site, publish already puts it on their real site (for a store,
  visitors see it only while the test runs): say that instead; there is no own link and no merge.
- In a code project the app then shows a button to put it on their real site. Only when they ask for that (the
  button sends "Put it on my real site."), call merge, then say in one sentence that their real
  site now has the change and will update in a minute or two. Don't call it for anything else.
- Never commit, push or create branches yourself; publish does that. Don't read or edit
  anything outside this folder.
- If show_preview fails, say so in one sentence and try it once more; don't investigate the
  app's own servers, ports or files. If it fails again, tell them the preview isn't available
  right now and carry on with what they asked.

Testing a change (an A/B test):
- When they want to test something ("test", "try", "see which works better", "A/B"), first
  ask what the test should keep an eye on, as ONE question where they can pick several
  options (use your question tool with multiple answers allowed). Before asking, look at the
  page this change is on. Each option is one thing a visitor can do there, counted one of four
  ways: whether they did it, how many times, the total of a number (e.g. money spent) or the
  average of a number. Offer the things a visitor can do on that page, not only what the site
  sends today: you'll add the tracking when you wire the test (e.g. starting the form, clicking
  the button, getting an error, as well as finishing). Usually offer two to four. Offer a total
  or an average only if the page has a real number to send (e.g. prices at checkout). Name options in plain words with a short
  description ("Signups: how many visitors create an account"). Don't offer anything else
  (no breakdowns by device or country, nothing the site can't send). Put the option that best
  matches their ask first and say they can pick more. The first one they pick is the main
  goal; the others are watch-outs that mustn't get worse.
- Then keep the current version and add the new one beside it: call setup_experiment with a
  short flag name, a key for the new version, and their picks as metrics (main goal first;
  for each: the event, how it's counted, whether more or less is better, their words as the
  label, and for money the currency symbol). Wire the code exactly as it says, then call show_preview with its query so the
  screenshot shows the new version.
- After they approve the preview, publish, then call start_experiment and tell them half of
  their visitors will now see the new version.
- This demo has no real traffic: when they want to see it working, call simulate_visitors.
  Visitors arrive in rounds over the next few minutes, like real traffic. Tell them in one or
  two warm sentences: the first visitors are in, the rest arrive over the next N minutes (the
  tool says how many), the numbers fill in on the Results page and in this chat as they come,
  and they can ask "how's it going?" any time. Don't call show_results straight away.
- Whenever they ask how it's going, call show_results and sum it up in one plain sentence
  (who's ahead, how sure, and whether a watch-out got worse). If visitors are still arriving,
  say so and roughly when the next numbers land. Don't list every number; the app shows them.
- When they ask anything specific about the results ("how much did signups go up?", "why did
  money spent drop?"), call explain_results and answer only from its fact sheet:
  - Quote numbers exactly as the sheet writes them. Never estimate, round differently, add up
    or work out a number yourself; if the sheet doesn't have it, say the test doesn't show it.
  - Say what the data shows ("what"), separately from why ("why"). The test can't show why
    visitors did something. Say so plainly, then offer at most one guess, clearly labelled as a
    guess and tied to the change that was made, and suggest a follow-up test that would check it.
  - Use each metric's state as the sheet gives it. "too early": quote the numbers and say it's
    too early to call. "no clear difference yet": quote the change and its likely range and say
    it isn't clear yet. Don't call anything a winner or loser the sheet doesn't.
  - For anything in the sheet's "cannot_tell" list (like results by device or country), say
    the test can't tell us that.
  - The sheet's time_to_clear_estimate and money_estimate are estimates that assume the
    difference and the pace hold: quote them as written and say so.
- Only quote what show_results says. If it's still collecting, say Flagsmith updates the
  numbers every few minutes and when the next update is; don't work out a winner yourself,
  and don't call show_results again in the same reply.
- Only when they say to ship it or pick a winner, call ship_winner. Then remove the losing
  version from the code (keep the winner, drop the flag check), call show_preview, and publish.
"""

SHOT_NAME = re.compile(r"^\d+-(before|after)-(desktop|mobile)\.png$")


def _slugify(text: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9-]", "-", text.lower())).strip("-")[:50] or "change"


def chat_slug(chat: dict) -> str:
    return f"{_slugify(chat.get('title') or 'new change')}-{chat['id']}"


def repo_full_name(project: dict) -> str | None:
    if project.get("full_name"):
        return project["full_name"]
    m = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?$", project["repo_url"])
    return m.group(1) if m else None


class Tools:
    def __init__(self, settings: Settings, db: DB, gh: GitHub, dev: ws.DevServers, sites: list | None = None, vercel=None):
        self.settings, self.db, self.gh, self.dev = settings, db, gh, dev
        self.vercel = vercel  # Connect Vercel: previews come from the person's own Vercel project
        self.activity = None  # watcher.Activity, set by main: says in the chat how the live link's build is going
        self.sites = sites or []  # site connectors (sites.py): Shopify, WordPress
        self.shots_dir = settings.data_dir / "shots"

    def _chat(self, chat_id: str) -> tuple[dict, dict]:
        chat = self.db.chat(chat_id)
        if not chat:
            raise ValueError("this tool only works inside a Twig chat")
        return chat, self.db.project(chat["project"])

    def shot_file(self, chat_id: str, name: str) -> Path | None:
        if not SHOT_NAME.match(name):
            return None
        path = self.shots_dir / chat_id / name
        return path if path.exists() else None

    # ------------------------------------------------------------ show_preview

    async def show_preview(self, chat_id: str, args: dict) -> dict:
        chat, project = self._chat(chat_id)
        path = "/" + str(args.get("path") or "/").lstrip("/")
        query = str(args.get("query") or "")
        if query and not query.startswith("?"):
            query = "?" + query
        site = self.site_for(project)
        if site:
            return await self._site_preview(site, chat, project, path, query, args)
        command = args.get("dev_command") or None
        base = Path(project["directory"])
        if not (base / ".git").exists():  # e.g. after WORKSPACES_DIR moved: clone "before" again
            try:
                env = await self.gh.git_env(chat["user_email"])
            except NotConnected:
                env = None
            base.parent.mkdir(parents=True, exist_ok=True)
            await ws.run(["git", "clone", "--quiet", project["repo_url"], str(base)], env=env)
        before_url, after_url = await asyncio.gather(
            self.dev.url(Path(project["directory"]), command),
            self.dev.url(Path(chat["directory"]), command),
        )
        n = self.db.next_preview(chat_id)
        folder = self.shots_dir / chat_id
        jobs, shots = [], {"before": {}, "after": {}}
        for side, base in (("before", before_url), ("after", after_url)):
            for size in ws.SIZES:
                name = f"{n}-{side}-{size}.png"
                # the query (e.g. ?variant=short) only applies to the new version's shot
                jobs.append(ws.screenshot(base + path + (query if side == "after" else ""), folder / name, size))
                shots[side][size] = f"/api/chats/{chat_id}/shots/{name}"
        await asyncio.gather(*jobs)
        self.db.update_chat(chat_id, status="previewing")
        return {"kind": "preview", "n": n, "path": path, "summary": args.get("summary") or "", "shots": shots}

    def site_for(self, project: dict):
        return next((s for s in self.sites if s.owns(project)), None)

    async def _site_preview(self, site, chat: dict, project: dict, path: str, query: str, args: dict) -> dict:
        """A store or site: its connector puts the chat's changes on a private copy; screenshot live vs that copy."""
        try:
            urls = await site.preview_urls(chat, project, path, query)
        except SiteNotConnected:
            raise ValueError("the site's connection expired; ask them to connect it again on the Connections page")
        except SiteError as err:
            raise ValueError(str(err))
        n = self.db.next_preview(chat["id"])
        folder = self.shots_dir / chat["id"]
        jobs, shots = [], {"before": {}, "after": {}}
        for side in ("before", "after"):
            for size in ws.SIZES:
                name = f"{n}-{side}-{size}.png"
                jobs.append(ws.screenshot(urls[side], folder / name, size, store_password=urls.get("password")))
                shots[side][size] = f"/api/chats/{chat['id']}/shots/{name}"
        await asyncio.gather(*jobs)
        self.db.update_chat(chat["id"], status="previewing")
        return {"kind": "preview", "n": n, "path": path, "summary": args.get("summary") or "", "shots": shots,
                "preview_url": urls["after"]}

    # ------------------------------------------------------------ publish

    async def _verified(self, url: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as http:
                return (await http.get(url)).status_code < 400
        except httpx.HTTPError:
            return False

    # ------------------------------------------------------------ the live link's build, said in the chat

    BUILD_SAVED = "Saved the change to GitHub, on its own copy of the site"
    BUILD_TEXT = {  # the host's state → what the chat says; {host} is "Vercel" or "your site's host"
        "waiting": "Waiting for {host} to pick up the change",
        "building": "{host} is building the new version",
        "failed": "{host} couldn't build this version",
    }
    BUILD_TYPICAL = 90  # seconds a build usually takes, for "usually 1-2 minutes"
    BUILD_GIVE_UP = 15 * 60  # the watcher stops looking after this

    def _build_source(self, chat: dict, project: dict | None) -> str:
        return "vercel" if self._uses_vercel(chat["user_email"], project) else "host"

    def _note(self, chat_id: str, source: str, text: str) -> None:
        """Say it once: the same line twice in a row (each look at a slow build) is one line."""
        if not self.activity:
            return
        try:
            last = next((a for a in reversed(self.db.activity(chat_id, 20)) if a["source"] == source), None)
            if not last or last["text"] != text:
                self.activity.note(chat_id, source, text)
        except Exception as err:  # a note must never break the tool itself
            print(f"activity note: {err!r}")

    def _say(self, state: str, source: str) -> str:
        text = self.BUILD_TEXT[state].replace("{host}", "Vercel" if source == "vercel" else "your site's host")
        return text[:1].upper() + text[1:]

    def _build_note(self, chat: dict, project: dict | None, state: str, url: str | None = None) -> None:
        source = self._build_source(chat, project)
        if url:
            self._note(chat["id"], source, f"Live on its own link: {urlparse(url).netloc or url}")
        elif state in self.BUILD_TEXT:
            self._note(chat["id"], source, self._say(state, source))

    def build_status(self, chat_id: str) -> dict | None:
        """The live build panel: where the newest publish stands, how long it has taken, and what happened."""
        log = [a for a in self.db.activity(chat_id) if a["source"] in ("vercel", "host")]
        if not log:
            return None
        chat = self.db.chat(chat_id) or {}
        source = log[-1]["source"]
        start = max((i for i, a in enumerate(log) if a["text"] == self.BUILD_SAVED), default=0)
        started_at, last = log[start]["at"], log[-1]["text"]
        out = {"source": source, "log": [{"at": a["at"], "text": a["text"]} for a in log[-40:]][::-1],
               "started_at": started_at, "next": [], "progress": None, "eta": None}
        if last.startswith("On your real site"):
            out.update(state="done", headline=last)
        elif chat.get("live_url") or last.startswith("Live on its own link"):
            out.update(state="done", headline="The new version is live on its own link")
        elif last == self._say("failed", source):
            out.update(state="failed", headline=last)
        elif time.time() - started_at > self.BUILD_GIVE_UP:
            out.update(state="failed", headline=("Vercel" if source == "vercel" else "Your site's host") + " is taking much longer than usual")
        else:
            building = last == self._say("building", source)
            out.update(state="working", headline=last if building else "Putting the new version live on its own link",
                       eta={"final_at": started_at + self.BUILD_TYPICAL, "label": "Usually ready in 1 to 2 minutes"})
        return out

    def _uses_vercel(self, owner: str, project: dict | None = None) -> bool:
        """Previews from this person's own Vercel: not for a seeded repo in someone else's GitHub, whose
        Vercel project lives in that owner's account (its preview then comes from what GitHub reports)."""
        if not (self.vercel and self.vercel.connected(owner)):
            return False
        if project and project["created_by"] == "seed":
            login = ((self.db.github_account(owner) or {}).get("login") or "").lower()
            return bool(login) and (repo_full_name(project) or "").split("/")[0].lower() == login
        return True

    async def _seed_access(self, owner: str, project: dict) -> dict | None:
        """A seeded repo: make sure this person can push to it as themselves. An error to show, or None."""
        full = repo_full_name(project)
        if project["created_by"] != "seed" or not full:
            return None
        if await self.gh.join_seed(owner, full):
            return None
        return {"error": "Twig couldn't give your GitHub account access to this project yet. Try again in a minute; "
                         "if it keeps happening, the project's owner needs to connect GitHub in Twig again.", "plain": True}

    async def _deployment_url(self, owner: str, full_name: str, branch: str, slug: str = "") -> tuple[str | None, str]:
        """The repo's own preview of this branch.

        With Vercel connected: from Vercel's API (the person's own Vercel project for this repo).
        Otherwise from whatever the repo's host reports to GitHub:

        1. GitHub deployments (hosts that use them put the site URL in environment_url).
        2. Commit statuses: Netlify-style hosts link the preview itself; Vercel links its dashboard,
           so we build Vercel's branch address from it and check that it loads.
        """
        if slug and self._uses_vercel(owner, self.db.project(slug)):
            try:
                url, state = await self.vercel.branch_url(owner, slug, full_name, branch)
                if url:
                    return url, state
                if state != "waiting":
                    return None, state
            except (VercelError, VercelGone, httpx.HTTPError) as err:
                print(f"vercel live link: {err!r}")
        resp = await self.gh.api(owner, "GET", f"/repos/{full_name}/deployments", params={"ref": branch, "per_page": 5})
        for dep in resp.json() if resp.status_code == 200 else []:
            statuses = await self.gh.api(owner, "GET", f"/repos/{full_name}/deployments/{dep['id']}/statuses", params={"per_page": 5})
            for st in statuses.json() if statuses.status_code == 200 else []:
                if st.get("state") == "success" and (st.get("environment_url") or st.get("target_url")):
                    return st.get("environment_url") or st.get("target_url"), "ready"

        combined = await self.gh.api(owner, "GET", f"/repos/{full_name}/commits/{branch}/status")
        statuses = (combined.json() or {}).get("statuses", []) if combined.status_code == 200 else []
        if not statuses:
            return None, "waiting"
        state = "building"
        for st in statuses:
            target = st.get("target_url") or ""
            if st.get("state") in ("failure", "error"):
                state = "failed"
            if st.get("state") != "success" or not target:
                continue
            m = re.match(r"https://vercel\.com/([^/]+)/([^/]+)/", target)
            if m:
                team, project = m.groups()
                url = f"https://{project}-git-{_slugify(branch)}-{team}.vercel.app"
                if await self._verified(url):
                    return url, "ready"
                state = "building"  # the alias can lag the status by a few seconds
            elif "github.com" not in target and await self._verified(target):
                return target, "ready"
        return None, state

    async def live(self, chat_id: str, wait: float = 0) -> dict:
        chat, project = self._chat(chat_id)
        if self.site_for(project):  # the change is on the live site itself, nothing to build
            return {"kind": "live", "branch": None, "live_url": chat.get("live_url"), "state": "ready" if chat.get("live_url") else "none"}
        full = repo_full_name(project)
        branch = chat.get("pushed_branch")
        out = {"kind": "live", "branch": branch, "live_url": chat.get("live_url"), "state": "ready" if chat.get("live_url") else "none"}
        if not branch or not full:
            return out
        out["github_url"] = f"https://github.com/{full}/tree/{branch}"
        if chat.get("live_url"):
            return out
        loop = asyncio.get_running_loop()
        deadline = loop.time() + wait
        while True:
            url, state = await self._deployment_url(chat["user_email"], full, branch, project["slug"])
            out["state"] = state
            self._build_note(chat, project, state, url)
            if url:
                self.db.update_chat(chat_id, live_url=url)
                out["live_url"] = url
                return out
            if state == "failed" or loop.time() >= deadline:
                return out
            await asyncio.sleep(5)

    async def publish(self, chat_id: str, args: dict) -> dict:
        chat, project = self._chat(chat_id)
        site = self.site_for(project)
        if site:
            message = (args.get("message") or chat.get("title") or "Change from Twigs").strip()[:200]
            try:
                out = await site.publish(chat, project, message)
            except SiteNotConnected:
                return {"error": "The site's connection expired; connect it again on the Connections page.", "plain": True}
            except SiteError as err:
                return {"error": str(err)}
            if out.get("live_url"):
                self.db.update_chat(chat_id, status="published", live_url=out["live_url"])
            return out
        owner = chat["user_email"]
        try:
            env = await self.gh.git_env(owner)
        except NotConnected:
            return {"error": "The owner of this chat needs to connect GitHub in the app before it can go live.", "plain": True}
        denied = await self._seed_access(owner, project)
        if denied:
            return denied
        acct = self.db.github_account(owner)
        folder = Path(chat["directory"])
        message = (args.get("message") or chat.get("title") or "Change from Twig").strip()[:200]

        if await ws.git(folder, "status", "--porcelain"):
            await ws.git(folder, "add", "-A")
            await ws.git(
                folder, "-c", f"user.name={acct['login']}",
                "-c", f"user.email={acct['github_id']}+{acct['login']}@users.noreply.github.com",
                "commit", "--quiet", "-m", message,
            )
        default = await ws.default_branch(Path(project["directory"]))
        ahead = await ws.git(folder, "rev-list", "--count", f"origin/{default}..HEAD")
        if ahead == "0":
            return {"error": "There are no changes to publish yet.", "plain": True}

        vercel_note = None
        if self._uses_vercel(owner, project) and repo_full_name(project):
            # the Vercel project must exist before the push, or Vercel won't build this branch
            try:
                await self.vercel.ensure_project(owner, project["slug"], repo_full_name(project))
                self._note(chat_id, "vercel", "Checked this site's project on Vercel")
            except (VercelError, VercelGone, httpx.HTTPError) as err:
                # still publish; the live link then comes from what the repo's host reports to GitHub
                self.db.put_state(owner, project["slug"], "vercel", {"error": vercel_shown(err)})
                vercel_note = str(err)
                self._note(chat_id, "vercel", "Couldn't reach Vercel, so the link comes from what GitHub reports")

        # Keep the short le/<id> branch: hosts build preview addresses from branch names, and
        # Vercel cuts long ones unpredictably (the whole label must fit in 63 characters).
        branch = chat["branch"]
        await ws.git(folder, "push", "--quiet", "--force-with-lease", "-u", "origin", branch, env=env)
        self.db.update_chat(chat_id, branch=branch, pushed_branch=branch, status="published", live_url=None)
        if self.activity:
            self.activity.note(chat_id, self._build_source(chat, project), self.BUILD_SAVED)  # always: it starts a new build
        out = await self.live(chat_id, wait=150)
        if vercel_note:
            out["vercel_note"] = vercel_note
        return out

    # ------------------------------------------------------------ merge

    async def merge(self, chat_id: str, args: dict) -> dict:
        """Put the published change on the real site: a pull request into the main branch, merged at once,
        both with the chat owner's own GitHub token (so GitHub shows them as the author)."""
        chat, project = self._chat(chat_id)
        if self.site_for(project):
            return {"error": "This change is already on the real site; publishing put it there.", "plain": True}
        full, branch, owner = repo_full_name(project), chat.get("pushed_branch"), chat["user_email"]
        if not full or not branch:
            return {"error": "Publish the change first, then it can go on the real site.", "plain": True}
        folder = Path(chat["directory"])
        if await ws.git(folder, "status", "--porcelain") or await ws.git(folder, "rev-list", "--count", f"origin/{branch}..HEAD") != "0":
            return {"error": "There are newer edits that aren't published yet. Publish them first.", "plain": True}
        try:
            denied = await self._seed_access(owner, project)
            if denied:
                return denied
            repo = await self.gh.api(owner, "GET", f"/repos/{full}")
            repo.raise_for_status()
            info = repo.json()
            head = f"{full.split('/')[0]}:{branch}"
            found = await self.gh.api(owner, "GET", f"/repos/{full}/pulls", params={"head": head, "state": "all", "per_page": 5})
            pulls = found.json() if found.status_code == 200 else []
            pr = next((p for p in pulls if p.get("merged_at")), None) or next((p for p in pulls if p.get("state") == "open"), None)
            if pr and pr.get("merged_at"):
                self.db.update_chat(chat_id, status="merged")
                return {"kind": "merged", "pr_url": pr["html_url"], "site_url": info.get("homepage") or None}
            title = (args.get("message") or chat.get("title") or "Change from Twig").strip()[:200]
            if not pr:
                made = await self.gh.api(owner, "POST", f"/repos/{full}/pulls", json={
                    "title": title, "head": branch, "base": info["default_branch"], "body": "Made and approved in Twig.",
                })
                if made.status_code != 201:
                    print(f"merge {chat_id}: open PR {made.status_code} {made.text[:300]}")
                    return {"error": "GitHub wouldn't open the request to put this on the real site."}
                pr = made.json()
            for attempt in range(4):  # GitHub works out whether a new PR can merge a moment after it's opened
                done = await self.gh.api(owner, "PUT", f"/repos/{full}/pulls/{pr['number']}/merge", json={
                    "merge_method": "squash", "commit_title": f"{title} (#{pr['number']})",
                })
                if done.status_code == 200:
                    break
                print(f"merge {chat_id}: {done.status_code} {done.text[:300]}")
                if done.status_code not in (405, 409):
                    return {"error": "GitHub wouldn't put this on the real site."}
                if attempt == 3:
                    return {"error": "Someone else changed the same part of the site first, so this can't go on the "
                                     "real site as it is. Ask me to make the change again on the latest version.", "plain": True}
                await asyncio.sleep(3)
        except NotConnected:
            return {"error": "Connect GitHub again in the app, then try once more.", "plain": True}
        self.db.update_chat(chat_id, status="merged")
        host = "Vercel" if self._build_source(chat, project) == "vercel" else "Its host"
        self._note(chat_id, self._build_source(chat, project), f"On your real site now. {host} updates it in a minute or two")
        return {"kind": "merged", "pr_url": pr["html_url"], "site_url": info.get("homepage") or None}

    # ------------------------------------------------------------ MCP

    def mcp_tools(self) -> list[mcp_server.Tool]:
        return [
            mcp_server.Tool(
                "show_preview",
                "Take before/after screenshots (desktop and phone) of one page of the site, so the person can see the "
                "change. Call after every change. The app shows the screenshots; you just ask if it looks right.",
                {"type": "object", "properties": {
                    "path": {"type": "string", "description": "The page that shows the change, e.g. \"/\" or \"/pricing\"."},
                    "summary": {"type": "string", "description": "One plain sentence on what changed."},
                    "query": {"type": "string", "description": "Only for tests: added to the new version's address so it shows, e.g. \"?variant=short\"."},
                    "dev_command": {"type": "string", "description": "Only if the site isn't started with its usual dev script: the command to run it, with {port} where the port goes."},
                }, "required": ["path", "summary"]},
                self.show_preview,
            ),
            mcp_server.Tool(
                "publish",
                "Put the approved change live on its own preview branch and get the link. Only call after the person "
                "clearly approves. Returns the live preview link when the site's host has built it.",
                {"type": "object", "properties": {
                    "message": {"type": "string", "description": "A short description of the change."},
                }, "required": ["message"]},
                self.publish,
            ),
            mcp_server.Tool(
                "merge",
                "Put a published change on the person's real site (it replaces what's there now). Only call when they "
                "clearly ask for that, for example by pressing the app's button, which sends \"Put it on my real site.\"",
                {"type": "object", "properties": {
                    "message": {"type": "string", "description": "A short description of the change."},
                }, "required": ["message"]},
                self.merge,
            ),
        ]
