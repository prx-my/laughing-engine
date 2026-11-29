#!/usr/bin/env bash
# Start the agent, the API and the web app. If any one stops, exit so Docker restarts the container.
cd /app/apps/opencode && node serve.mjs &
cd /app/apps/api && uv run --frozen --no-dev uvicorn main:app --host 0.0.0.0 --port 8000 --no-access-log &  # no access log: URLs carry sign-in codes and tokens
# 0.0.0.0 is the compose network only (no host port): cloudflared sends /api and /auth straight here, so a
# local Next pointed at the live server keeps its localhost address for sign-in (see docs/setup.md)
cd /app/apps/web && pnpm exec next start -H 0.0.0.0 -p 3000 &
wait -n
exit 1
