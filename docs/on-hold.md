# On hold

From the vision in [`README.md`](../README.md) and [`opencode.md`](../opencode.md). Parked, not dropped.

- **Connect your own Flagsmith** as a workspace connection (today the team's account is used for everyone).
- **Analytics connectors** (GA, PostHog…). Today: Flagsmith Experimentation only.
- **More channels:** Telegram (backup if time allows), Slack, Discord, email, SMS, API/CLI — same adapter shape as WhatsApp ([connectors.md](connectors.md)).
- **One container per workspace** and **Postgres**. Today: one shared container and SQLite on the VPS.
- **Proactive pings** ("day 3: how is it going?") and scheduled reports.
- **Report export** (`report.pdf`) and data export.
- **Audit view and rollback UI** beyond Gate 2.
- **Meter**: plans, limits, credits, invoices — no limits are enforced today. opencode's per-message cost store is the source.
- **Revenue line** in the verdict ("~$400/mo").
- **Claude Agent SDK** behind the same one function.
- **Track 04** as a standalone Agent Skill — decide at submission.
