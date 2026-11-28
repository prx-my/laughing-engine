# On hold

From the vision in [`README.md`](../README.md) and [`opencode.md`](../opencode.md). Nothing dropped — just later.

- **Organisations → projects**, seats, roles. (Now: an allowlist and a seeded project.)
- **Connector platform** for Flagsmith and analytics: one popup each, revoke in one click. (GitHub is being built now as an OAuth App; Vercel is next in [plan.md](plan.md).)
- **One `/oauth/callback` routed by `state`** to the right workspace container.
- **Managed analytics connectors** (GA, PostHog…). (Now: Flagsmith Experimentation only.)
- **Channels**: WhatsApp, Telegram, Discord, Slack, email, SMS, API/CLI, embed, plus adapters into one command. The API's three doors (send, read, watch) are what an adapter would call. (Now: web chat.)
- **One container per workspace**, per-workspace volumes, read-only `opencode.json`. Needed before strangers can sign in ([architecture.md](architecture.md#when-it-goes-live)).
- **VPS hosting and Postgres.** (Now: a laptop and SQLite.)
- **Proactive pings** ("day 3: how is it going?") on any channel.
- **Report export** (`report.pdf`) and data export.
- **Workspace extras**: history across runs, audit view, rollback UI beyond Gate 2.
- **Meter**: credits → invoice → renew; seats, agency, enterprise. opencode's per-message cost store is the future source.
- **Revenue line** in the verdict ("~$400/mo").
- **Claude Agent SDK** behind the same one function.
- **Track 04** as a standalone Agent Skill — decide at submission.
