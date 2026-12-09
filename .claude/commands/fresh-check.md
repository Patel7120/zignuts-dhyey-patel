---
description: Verify the app comes up from a clean state like a reviewer would
---
Run `docker compose down -v`, then `docker compose up --build -d`. Wait for the api health check
(`curl -s localhost:8000/health`), then log in as each seeded user from docs/SPEC.md via curl and
call GET /projects and GET /auth/me. Report which projects each user sees and how many permissions
they hold (ADMIN 7, PM 6, MEMBER 2), and whether that matches the SPEC. `former@demo.io` must get 401.
Finally run the test suite: `docker compose run --rm -v "$PWD/backend:/app" api pytest -q`. Summarise in a short table.
