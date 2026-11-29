# One container for the whole app, as `pnpm dev` runs it on a laptop: opencode (the agent),
# FastAPI (apps/api) and Next (apps/web) on localhost, so chats' folders and /mcp just work.
FROM node:22-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /uvx /usr/local/bin/
# opencode pinned to the API version apps/api/opencode_client.py was written against
RUN npm install -g pnpm@10.30.3 @opencode/cli@2.3.0

WORKDIR /app
# dependencies first, so code changes don't reinstall them
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml turbo.json ./
COPY apps/web/package.json apps/web/
COPY apps/api/package.json apps/api/pyproject.toml apps/api/uv.lock apps/api/
COPY apps/opencode/package.json apps/opencode/
RUN pnpm install --frozen-lockfile
# screenshots (apps/api/shoot.py) fall back to Playwright's own Chromium on Linux
RUN cd apps/api && uv sync --frozen --no-dev && uv run --no-dev playwright install --with-deps chromium

COPY . .
RUN pnpm --filter web build

# Flagsmith's own dashboard (read-only for shared links): just its built files (~10 MB without debug maps),
# copied out of the official image. Keep the version in step with VERSION in apps/api/flagsmith_dashboard.py.
COPY --from=flagsmith/flagsmith-frontend:2.295.2 /srv/bt/public/static /app/flagsmith-dashboard/static
RUN find /app/flagsmith-dashboard -name "*.map" -delete

CMD ["bash", "deploy/start.sh"]
