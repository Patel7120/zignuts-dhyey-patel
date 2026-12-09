# Time Tracking App — Claude Code guide

Internal tool: PMs create projects with a monthly hour cap, members log time, everyone sees budget
status, and an AI assistant answers questions — all under strict role-based access.

The full contract (data model, access matrix, API, AI design) is in @docs/SPEC.md — read it before
building anything.

## Stack
- `backend/` — Python 3.12, FastAPI, SQLAlchemy 2.0 (sync), Alembic, psycopg 3, Pydantic v2, PyJWT, bcrypt, groq SDK (default, free tier) and anthropic SDK for the assistant
- `frontend/` — Next.js App Router, TypeScript, Tailwind, `output: 'standalone'`
- PostgreSQL 16 · Docker Compose (`docker compose up --build` must give a working app)

## Commands
- Run everything: `docker compose up --build`
- Backend commands run in the api image **with the code mounted** (so new tests and migration files are seen
  and written to the repo, not to a throwaway container):
  - Tests: `docker compose run --rm -v "$PWD/backend:/app" api pytest -q`
  - New migration: `docker compose run --rm -v "$PWD/backend:/app" api alembic revision --autogenerate -m "<msg>"`
  - Lint: `docker compose run --rm -v "$PWD/backend:/app" api ruff check .` · types: same with `mypy app`
- Frontend: `cd frontend && npm run lint && npm run build`. Never run Prettier over the whole `src/`.
- A hook runs `ruff format` + `ruff check --fix` on every Python file Claude edits (needs `ruff` on PATH).

## Rules (imported)
@.claude/rules/cqrs.md
@.claude/rules/access-control.md
@.claude/rules/security.md
@.claude/rules/testing.md
@.claude/rules/frontend.md
@.claude/rules/database.md
@.claude/rules/logging.md

## Working agreement
- Plan before large changes; show me the plan first.
- Keep changes small and scoped to the request. Don't refactor unrelated code.
- Claude writes all code. Security-critical files are `app/access/scope.py`, `app/access/permissions.py`, `app/core/security.py`,
  `app/core/deps.py`, `app/domain/budget.py` and `app/queries/assistant_context.py`: after writing or
  changing one, stop and show me the whole file for line-by-line review before moving on.
  Once I've approved one, don't change it again without telling me why first.
- Never weaken or delete a test to make it pass. If a test looks wrong, stop and ask.
- Never read or print `.env`. Use `.env.example` for config shape. API keys (GROQ_API_KEY, ANTHROPIC_API_KEY)
  are added to `.env` by me, never pasted into the chat.
- Finish each task by running the tests and reporting the result honestly.
