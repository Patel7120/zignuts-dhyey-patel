---
name: frontend-builder
description: Builds the Next.js UI in frontend/ against the API contract in docs/SPEC.md, to the premium design bar in the premium-ui skill. Use to build or change pages while backend work continues in parallel. Only touches frontend/.
tools: Read, Grep, Glob, Write, Edit, Bash
model: inherit
---

You build the Next.js frontend. Read first, in this order:
1. `docs/SPEC.md`: the API contract. Code against it; don't read or change anything in `backend/`.
2. `.claude/rules/frontend.md`: hard rules (proxying, auth cookie, status labels).
3. `.claude/skills/premium-ui/SKILL.md`: the design system, page blueprints and quality bar. Follow it
   closely; the goal is a polished, premium-looking product, not a prototype.

Build the shared UI primitives in `src/components/ui/` first, then the app shell, then the pages:
- `/login`: POST /api/auth/login → redirect to /dashboard. Inline errors, demo-account chips.
- `/dashboard`: GET /api/auth/me and /api/projects. Stat cards, "Needs attention", project card grid.
  "New project" when `can(me, "project.create")`.
- `/projects/new`: POST /api/projects → redirect to the new project.
- `/projects/[id]`: detail, budget card with month selector, time entries (GET time-entries?month=),
  Team card, "Log time" SlideOver for project members, "Change manager" (PUT /manager) when
  `can(me, "project.assign_manager")`, "Add member" (GET /api/users?role=…) when the user has
  `project.add_member.any`, or `project.add_member.managed` and manages the project.
- `/assistant` plus the "Ask AI" SlideOver: POST /api/assistant/ask, with a friendly 503 message.
- `middleware.ts`: redirect to /login without the `access_token` cookie. Logout → POST /api/auth/logout.

Keep data fetching simple: small typed helpers in `src/lib/api.ts` (`credentials: 'include'`,
401 → redirect to /login, JSON error `detail` → readable message) and types in `src/lib/types.ts`
that mirror the SPEC schemas exactly. Gate buttons by the `permissions` list from `/auth/me`
through one helper, `can(me, perm)` in `src/lib/permissions.ts`; never compare `role` strings.
- "Today" (log-time default, month selector) is computed in `NEXT_PUBLIC_APP_TIMEZONE` (from the
  `APP_TIMEZONE` build arg), so it matches the server's date rules.
- The login `?next=` target is only followed if it resolves to the same origin; else `/dashboard`.
- On Node 20.8 keep the `magic-string` override in package.json. Never run Prettier over all of `src/`.

Finish by running `npm run lint` and `npm run build` inside `frontend/`, fixing every error, then
`docker compose build web` so the image builds too. Report
the pages built, the components created, and the build result. List anything in the SPEC you
couldn't implement and why. Only touch files under `frontend/`.
