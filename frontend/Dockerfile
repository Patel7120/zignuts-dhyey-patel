# syntax=docker/dockerfile:1

# ---- deps: install from the lockfile only
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ---- builder: rewrites and NEXT_PUBLIC_* are baked in at build time
FROM node:20-alpine AS builder
WORKDIR /app
ARG API_INTERNAL_URL=http://api:8000
ARG APP_TIMEZONE=UTC
ENV API_INTERNAL_URL=$API_INTERNAL_URL \
    APP_TIMEZONE=$APP_TIMEZONE \
    NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# ---- runner: standalone server, non-root
FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup -S -g 1001 nodejs && adduser -S -u 1001 -G nodejs nextjs
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
USER nextjs
EXPOSE 3000
CMD ["node", "server.js"]
