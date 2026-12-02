# syntax=docker/dockerfile:1
FROM node:20-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:20-bookworm-slim AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:20-bookworm-slim AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV HOSTNAME=0.0.0.0

RUN apt-get update && apt-get install -y --no-install-recommends util-linux && rm -rf /var/lib/apt/lists/* \
  && groupadd --system --gid 1001 kanbo && useradd --system --uid 1001 --gid kanbo kanbo
COPY --from=builder --chown=kanbo:kanbo /app/public ./public
COPY --from=builder --chown=kanbo:kanbo /app/.next/standalone ./
COPY --from=builder --chown=kanbo:kanbo /app/.next/static ./.next/static
COPY --from=builder --chown=kanbo:kanbo /app/scripts/agent-worker.mjs ./scripts/agent-worker.mjs
# Kept in the runtime image so an operator can run the secret-safe OAuth
# preflight with `docker compose run --rm kanbo node scripts/...`.
COPY --from=builder --chown=kanbo:kanbo /app/scripts/chatgpt-oauth-preflight.mjs ./scripts/chatgpt-oauth-preflight.mjs
COPY --chown=kanbo:kanbo docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod 755 /app/docker-entrypoint.sh && mkdir -p /app/data /app/storage/uploads && chown -R kanbo:kanbo /app/data /app/storage

VOLUME ["/app/data", "/app/storage/uploads"]
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["node", "server.js"]
