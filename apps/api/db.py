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

    # one opencode session per (user, project)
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
