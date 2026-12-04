"""SQLite persistence (docs/decisions.md: SQLite until a VPS exists).

The conversation itself lives in opencode's session, so it is not copied here.
We keep: the projects, which opencode session is each user's chat in a project,
and a small per-project key/value state (after recruit's `project_state`).
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
create table if not exists projects (
  slug text primary key,
  title text not null,
  repo_url text not null,
  directory text not null,
  created_by text not null,
  created_at text not null default (datetime('now')),
  full_name text,
  private integer not null default 0
);
create table if not exists github_accounts (
  user_email text primary key,
  github_id integer not null,
  login text not null,
  access_token text not null,
  access_expires_at text,
  refresh_token text,
  refresh_expires_at text,
  scope text,
  connected_at text not null default (datetime('now'))
);
create table if not exists chats (
  id text primary key,
  project text not null references projects(slug) on delete cascade,
  user_email text not null,
  session_id text not null,
  title text,
  branch text not null,
  directory text not null,
  status text not null default 'open',
  live_url text,
  pushed_branch text,
  previews integer not null default 0,
  created_at text not null default (datetime('now')),
  updated_at text not null default (datetime('now'))
);
create index if not exists chats_by_project on chats (project, user_email, updated_at);
create table if not exists flagsmith_envs (
  project text primary key references projects(slug) on delete cascade,
  environment_id integer not null,
  environment_key text not null
);
create table if not exists experiments (
  chat_id text primary key references chats(id) on delete cascade,
  flag text not null,
  feature_id integer not null,
  variant_key text not null,
  variation_id integer not null,
  event text not null,
  metric_id integer not null,
  experiment_id integer,
  status text not null default 'ready',
  results text,
  metrics text,      -- what the test counts: the goal first, then watch-outs (JSON)
  history text,      -- the numbers at each Flagsmith recalculation, for the charts (JSON)
  rounds text,       -- simulated visitors still to send, in rounds (JSON)
  updated_at text not null default (datetime('now'))
);
create table if not exists project_sessions (
  user_email text not null,
  slug text not null references projects(slug) on delete cascade,
  session_id text not null,
  created_at text not null default (datetime('now')),
  primary key (user_email, slug)
);
create table if not exists project_state (
  user_email text not null,
  slug text not null references projects(slug) on delete cascade,
  key text not null,
  data text not null,
  updated_at text not null default (datetime('now')),
  primary key (user_email, slug, key)
);
-- Slack workspaces Twigs is installed in: one bot token each (encrypted)
create table if not exists slack_teams (
  team_id text primary key,
  team_name text,
  bot_token text not null,
  bot_user_id text,
  installed_by text not null,       -- the Twigs user who added it
  installed_at text not null default (datetime('now'))
);
-- a chat account (a WhatsApp number, a Slack "<team>:<user>", ...) linked to one user
create table if not exists chat_links (
  channel text not null,
  handle text not null,
  user_email text not null,
  linked_at text not null default (datetime('now')),
  current_chat text,  -- the chat this account's messages go to; empty = the next message starts one
  primary key (channel, handle),
  unique (channel, user_email)
);
-- short codes shown on /connect and sent to the bot to link; single use
create table if not exists link_codes (
  code text primary key,
  user_email text not null,
  expires_at text not null
);
-- WordPress sites connected through the Twigs plugin (the site key arrives here encrypted)
create table if not exists wordpress_sites (
  user_email text not null,
  site_url text not null,            -- normalized, ends with /
  site_key text not null,
  name text,
  connected_at text not null default (datetime('now')),
  primary key (user_email, site_url)
);
-- Shopify stores a user connected (tokens and the storefront password arrive here encrypted)
create table if not exists shopify_stores (
  user_email text not null,
  shop text not null,                -- <name>.myshopify.com
  access_token text not null,
  access_expires_at text,
  refresh_token text,
  refresh_expires_at text,
  scope text,
  storefront_password text,          -- development stores show a password page to visitors
  connected_at text not null default (datetime('now')),
  primary key (user_email, shop)
);
-- Vercel (the Twig Bot integration): one account or team per user; the token arrives encrypted
create table if not exists vercel_accounts (
  user_email text primary key,
  access_token text not null,
  team_id text,
  vercel_user_id text,
  configuration_id text,
  access_expires_at text,            -- Twig Bot issues ~1-hour tokens; renewed per installation
  account text,                      -- the username or team slug, for showing
  connected_at text not null default (datetime('now'))
);
-- what Twig did in the background for a chat (Flagsmith test, the live link's build), in plain words
create table if not exists activity (
  id integer primary key autoincrement,
  chat_id text not null references chats(id) on delete cascade,
  source text not null,              -- flagsmith | vercel | host
  at real not null,                  -- unix time
  text text not null
);
create index if not exists activity_by_chat on activity (chat_id, id);
"""


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            # databases made before GitHub projects existed
            cols = {r["name"] for r in conn.execute("pragma table_info(projects)")}
            if "full_name" not in cols:
                conn.execute("alter table projects add column full_name text")
            if "private" not in cols:
                conn.execute("alter table projects add column private integer not null default 0")
            have = {r["name"] for r in conn.execute("pragma table_info(experiments)")}
            for col in ("metrics", "history", "rounds"):
                if col not in have:
                    conn.execute(f"alter table experiments add column {col} text")
            if "access_expires_at" not in {r["name"] for r in conn.execute("pragma table_info(vercel_accounts)")}:
                conn.execute("alter table vercel_accounts add column access_expires_at text")
            if "current_chat" not in {r["name"] for r in conn.execute("pragma table_info(chat_links)")}:
                conn.execute("alter table chat_links add column current_chat text")

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("pragma foreign_keys = on")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # projects
    def projects(self, user: str | None = None) -> list[dict]:
        """All projects, or the ones this user can see: the seeded ones plus their own."""
        with self.connect() as conn:
            if user is None:
                return [dict(r) for r in conn.execute("select * from projects order by created_at")]
            return [dict(r) for r in conn.execute(
                "select * from projects where created_by in ('seed', ?) order by created_at", (user,)
            )]

    def project(self, slug: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from projects where slug = ?", (slug,)).fetchone()
        return dict(row) if row else None

    def add_project(self, slug: str, title: str, repo_url: str, directory: str, created_by: str,
                    full_name: str | None = None, private: bool = False) -> None:
        with self.connect() as conn:
            conn.execute(
                "insert or ignore into projects (slug, title, repo_url, directory, created_by, full_name, private) "
                "values (?, ?, ?, ?, ?, ?, ?)",
                (slug, title, repo_url, directory, created_by, full_name, int(private)),
            )

    def move_project(self, slug: str, directory: str) -> None:
        with self.connect() as conn:
            conn.execute("update projects set directory = ? where slug = ?", (directory, slug))

    def project_for_repo(self, user: str, full_name: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "select * from projects where created_by = ? and lower(full_name) = lower(?)", (user, full_name)
            ).fetchone()
        return dict(row) if row else None

    # GitHub connection (tokens arrive here already encrypted)
    def github_account(self, user: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from github_accounts where user_email = ?", (user,)).fetchone()
        return dict(row) if row else None

    def github_account_by_login(self, login: str) -> dict | None:
        """The account here that connected this GitHub user (the newest, if several did)."""
        with self.connect() as conn:
            row = conn.execute(
                "select * from github_accounts where lower(login) = lower(?) order by connected_at desc", (login,)
            ).fetchone()
        return dict(row) if row else None

    def save_github_account(self, user: str, **fields) -> None:
        cols = ["user_email", *fields]
        with self.connect() as conn:
            conn.execute(
                f"insert into github_accounts ({', '.join(cols)}) values ({', '.join('?' for _ in cols)}) "
                f"on conflict (user_email) do update set {', '.join(f'{c} = excluded.{c}' for c in fields)}",
                (user, *fields.values()),
            )

    def delete_github_account(self, user: str) -> None:
        with self.connect() as conn:
            conn.execute("delete from github_accounts where user_email = ?", (user,))

    # Vercel
    def vercel_account(self, user: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from vercel_accounts where user_email = ?", (user,)).fetchone()
        return dict(row) if row else None

    def save_vercel_account(self, user: str, **fields) -> None:
        cols = ["user_email", *fields]
        with self.connect() as conn:
            conn.execute(
                f"insert into vercel_accounts ({', '.join(cols)}) values ({', '.join('?' for _ in cols)}) "
                f"on conflict (user_email) do update set {', '.join(f'{c} = excluded.{c}' for c in fields)}, "
                "connected_at = datetime('now')",
                (user, *fields.values()),
            )

    def update_vercel_account(self, user: str, **fields) -> None:
        with self.connect() as conn:
            conn.execute(f"update vercel_accounts set {', '.join(f'{c} = ?' for c in fields)} where user_email = ?",
                         (*fields.values(), user))

    def delete_vercel_account(self, user: str) -> None:
        with self.connect() as conn:
            conn.execute("delete from vercel_accounts where user_email = ?", (user,))

    # Shopify stores
    def save_shopify_store(self, user: str, shop: str, **fields) -> None:
        cols = ["user_email", "shop", *fields]
        updates = ", ".join(f"{c} = excluded.{c}" for c in fields) or "shop = excluded.shop"
        with self.connect() as conn:
            conn.execute(
                f"insert into shopify_stores ({', '.join(cols)}) values ({', '.join('?' for _ in cols)}) "
                f"on conflict (user_email, shop) do update set {updates}",
                (user, shop, *fields.values()),
            )

    def update_shopify_store(self, user: str, shop: str, **fields) -> None:
        with self.connect() as conn:
            conn.execute(f"update shopify_stores set {', '.join(f'{c} = ?' for c in fields)} where user_email = ? and shop = ?",
                         (*fields.values(), user, shop))

    def shopify_store(self, user: str, shop: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from shopify_stores where user_email = ? and shop = ?", (user, shop)).fetchone()
        return dict(row) if row else None

    def shopify_stores(self, user: str) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("select * from shopify_stores where user_email = ? order by connected_at", (user,))]

    def delete_shopify_store(self, user: str, shop: str) -> None:
        with self.connect() as conn:
            conn.execute("delete from shopify_stores where user_email = ? and shop = ?", (user, shop))

    def delete_shop(self, shop: str) -> None:
        """Every user's connection to this store (Shopify's shop/redact)."""
        with self.connect() as conn:
            conn.execute("delete from shopify_stores where shop = ?", (shop,))

    # chats: one opencode session, folder and branch each
    def add_chat(self, **fields) -> None:
        cols = list(fields)
        with self.connect() as conn:
            conn.execute(f"insert into chats ({', '.join(cols)}) values ({', '.join('?' for _ in cols)})", tuple(fields.values()))

    def chat(self, chat_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from chats where id = ?", (chat_id,)).fetchone()
        return dict(row) if row else None

    def chats(self, project: str, user: str) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(
                "select * from chats where project = ? and user_email = ? order by updated_at desc", (project, user)
            )]

    def project_chats(self, project: str) -> list[dict]:
        """Every chat in a project, whoever started it (what a shared link shows)."""
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("select * from chats where project = ? order by updated_at desc", (project,))]

    def update_chat(self, chat_id: str, **fields) -> None:
        sets = "".join(f"{c} = ?, " for c in fields)  # no fields = just bump updated_at
        with self.connect() as conn:
            conn.execute(f"update chats set {sets}updated_at = datetime('now') where id = ?", (*fields.values(), chat_id))

    def next_preview(self, chat_id: str) -> int:
        with self.connect() as conn:
            conn.execute("update chats set previews = previews + 1 where id = ?", (chat_id,))
            return conn.execute("select previews from chats where id = ?", (chat_id,)).fetchone()["previews"]

    # Flagsmith: an environment per app project, an experiment per chat
    def flagsmith_env(self, project: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from flagsmith_envs where project = ?", (project,)).fetchone()
        return dict(row) if row else None

    def set_flagsmith_env(self, project: str, environment_id: int, environment_key: str) -> None:
        with self.connect() as conn:
            conn.execute("insert or replace into flagsmith_envs (project, environment_id, environment_key) values (?, ?, ?)",
                         (project, environment_id, environment_key))

    def running_experiments(self, project: str, but_not: str = "") -> list[dict]:
        """Tests running right now on this project's site, from any of its chats except `but_not`."""
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(
                "select experiments.chat_id, experiments.flag, chats.title from experiments join chats on chats.id = experiments.chat_id "
                "where chats.project = ? and experiments.status = 'running' and experiments.chat_id != ?", (project, but_not))]

    def experiment(self, chat_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from experiments where chat_id = ?", (chat_id,)).fetchone()
        if not row:
            return None
        out = dict(row)
        for col in ("results", "metrics", "history", "rounds"):
            out[col] = json.loads(out[col]) if out.get(col) else None
        return out

    def save_experiment(self, chat_id: str, **fields) -> None:
        for col in ("results", "metrics", "history", "rounds"):
            if col in fields and fields[col] is not None:
                fields[col] = json.dumps(fields[col])
        cols = list(fields)
        with self.connect() as conn:
            exists = conn.execute("select 1 from experiments where chat_id = ?", (chat_id,)).fetchone()
            if exists:
                conn.execute(f"update experiments set {''.join(f'{c} = ?, ' for c in cols)}updated_at = datetime('now') where chat_id = ?",
                             (*fields.values(), chat_id))
            else:
                conn.execute(f"insert into experiments (chat_id, {', '.join(cols)}) values (?, {', '.join('?' for _ in cols)})",
                             (chat_id, *fields.values()))

    # one opencode session per (user, project) — the first chat design, kept for old data
    def session_of(self, user: str, slug: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(
                "select session_id from project_sessions where user_email = ? and slug = ?", (user, slug)
            ).fetchone()
        return row["session_id"] if row else None

    def set_session(self, user: str, slug: str, session_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "insert into project_sessions (user_email, slug, session_id) values (?, ?, ?) "
                "on conflict (user_email, slug) do update set session_id = excluded.session_id, created_at = datetime('now')",
                (user, slug, session_id),
            )

    # per-project state
    def get_state(self, user: str, slug: str, key: str):
        with self.connect() as conn:
            row = conn.execute(
                "select data from project_state where user_email = ? and slug = ? and key = ?", (user, slug, key)
            ).fetchone()
        return json.loads(row["data"]) if row else None

    def put_state(self, user: str, slug: str, key: str, data) -> None:
        with self.connect() as conn:
            conn.execute(
                "insert into project_state (user_email, slug, key, data) values (?, ?, ?, ?) "
                "on conflict (user_email, slug, key) do update set data = excluded.data, updated_at = datetime('now')",
                (user, slug, key, json.dumps(data)),
            )

    def delete_state(self, user: str, slug: str, key: str) -> None:
        with self.connect() as conn:
            conn.execute("delete from project_state where user_email = ? and slug = ? and key = ?", (user, slug, key))

    # chat links: which user a WhatsApp number (or other chat account) belongs to
    def add_link_code(self, user: str, code: str, minutes: int) -> None:
        with self.connect() as conn:
            conn.execute("delete from link_codes where user_email = ? or expires_at <= datetime('now')", (user,))
            conn.execute(
                "insert into link_codes (code, user_email, expires_at) values (?, ?, datetime('now', ?))",
                (code, user, f"+{minutes} minutes"),
            )

    def claim_link_code(self, code: str, channel: str, handle: str) -> str | None:
        """Use up a live code and link this chat account to its user; the user's email, or None."""
        with self.connect() as conn:
            row = conn.execute(
                "delete from link_codes where code = ? and expires_at > datetime('now') returning user_email", (code,)
            ).fetchone()
            if not row:
                return None
            # one account per user per channel, one user per account: replace both sides
            conn.execute(
                "delete from chat_links where channel = ? and (handle = ? or user_email = ?)",
                (channel, handle, row["user_email"]),
            )
            conn.execute(
                "insert into chat_links (channel, handle, user_email) values (?, ?, ?)", (channel, handle, row["user_email"])
            )
            return row["user_email"]

    def link_chat(self, channel: str, handle: str, user: str) -> None:
        """Link a chat account straight away (an OAuth install already proved who it is)."""
        with self.connect() as conn:
            conn.execute("delete from chat_links where channel = ? and (handle = ? or user_email = ?)", (channel, handle, user))
            conn.execute("insert into chat_links (channel, handle, user_email) values (?, ?, ?)", (channel, handle, user))

    def save_slack_team(self, team_id: str, **fields) -> None:
        cols = ["team_id", *fields]
        with self.connect() as conn:
            conn.execute(
                f"insert into slack_teams ({', '.join(cols)}) values ({', '.join('?' for _ in cols)}) "
                f"on conflict (team_id) do update set {', '.join(f'{c} = excluded.{c}' for c in fields)}",
                (team_id, *fields.values()),
            )

    def slack_team(self, team_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from slack_teams where team_id = ?", (team_id,)).fetchone()
        return dict(row) if row else None

    def chat_user(self, channel: str, handle: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("select user_email from chat_links where channel = ? and handle = ?", (channel, handle)).fetchone()
        return row["user_email"] if row else None

    def chat_link(self, channel: str, user: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from chat_links where channel = ? and user_email = ?", (channel, user)).fetchone()
        return dict(row) if row else None

    def delete_chat_link(self, channel: str, user: str) -> None:
        with self.connect() as conn:
            conn.execute("delete from chat_links where channel = ? and user_email = ?", (channel, user))

    def set_current_chat(self, channel: str, handle: str, chat_id: str | None) -> None:
        with self.connect() as conn:
            conn.execute("update chat_links set current_chat = ? where channel = ? and handle = ?", (chat_id, channel, handle))

    def current_chat(self, channel: str, handle: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "select chats.* from chat_links join chats on chats.id = chat_links.current_chat "
                "where chat_links.channel = ? and chat_links.handle = ?", (channel, handle)
            ).fetchone()
        return dict(row) if row else None

    # WordPress sites
    def save_wordpress_site(self, user: str, site: str, **fields) -> None:
        cols = ["user_email", "site_url", *fields]
        with self.connect() as conn:
            conn.execute(
                f"insert into wordpress_sites ({', '.join(cols)}) values ({', '.join('?' for _ in cols)}) "
                f"on conflict (user_email, site_url) do update set {', '.join(f'{c} = excluded.{c}' for c in fields)}",
                (user, site, *fields.values()),
            )

    def wordpress_site(self, user: str, site: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("select * from wordpress_sites where user_email = ? and site_url = ?", (user, site)).fetchone()
        return dict(row) if row else None

    def wordpress_sites(self, user: str) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("select * from wordpress_sites where user_email = ? order by connected_at", (user,))]

    def delete_wordpress_site(self, user: str, site: str) -> None:
        with self.connect() as conn:
            conn.execute("delete from wordpress_sites where user_email = ? and site_url = ?", (user, site))

    # background activity, newest last
    def add_activity(self, chat_id: str, source: str, text: str, at: float) -> None:
        with self.connect() as conn:
            conn.execute("insert into activity (chat_id, source, at, text) values (?, ?, ?, ?)", (chat_id, source, at, text))

    def activity(self, chat_id: str, limit: int = 200) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("select source, at, text from activity where chat_id = ? order by id desc limit ?", (chat_id, limit))
            return [dict(r) for r in rows][::-1]
