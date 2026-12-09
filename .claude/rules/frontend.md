# Frontend rules

- Call the backend only via relative `/api/*` with `credentials: 'include'`.
  `next.config` rewrites `/api/:path*` → `${API_INTERNAL_URL}/:path*` (build arg, default `http://api:8000`).
- Never store tokens in localStorage; auth is the httpOnly cookie.
- `middleware.ts` redirects to `/login` when the `access_token` cookie is missing.
- Hide buttons by **permission**, from `/auth/me` `permissions` via `can(me, perm)`; never compare
  role strings. Hiding is UX only, never the security boundary.
- "Today" is computed in `NEXT_PUBLIC_APP_TIMEZONE` (build arg `APP_TIMEZONE`), matching the server.
- The login `?next=` redirect is followed only when it resolves to the same origin (no open redirect).
- Budget status colours: OK green, WARNING amber ("Within 10% of cap"), OVER red ("Over cap by X h").
  Always show a text label too, not colour alone.
- Next.js 15 (App Router). Node 20.8 locally can't run Next 16, and Next 16 renames `middleware.ts`.
  Keep the `magic-string` `^0.30.21` override in package.json for Node 20.8.
- Run `npm run lint && npm run build`; never run Prettier over the whole `src/`.
- Design: follow the `premium-ui` skill (tokens, app shell, page blueprints, states). Every data view
  has loading (skeleton), empty, error and success states.
- Keep it simple: Tailwind, `lucide-react` icons, `next/font` Inter, `clsx`. No component library,
  no global state library, no animation library.
