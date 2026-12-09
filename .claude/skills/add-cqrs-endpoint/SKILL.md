---
name: add-cqrs-endpoint
description: How to add a backend endpoint in this repo the CQRS way — command or query handler, Pydantic schemas, thin route, scope check and tests. Use whenever adding or changing a FastAPI route.
---

# Adding an endpoint

1. **Decide: command or query.** Writes data → `app/commands/<use_case>.py`. Reads only → `app/queries/<name>.py`.
2. **Schemas** in `app/schemas/<area>.py`: `XIn` for input (with validation), `XOut` for output.
   Never include `password_hash`. Use `Decimal` for hours.
3. **Handler** signature: `def handle(db: Session, user: User, ...) -> XOut`.
   - Project-specific: start with `project = get_scoped_project_or_404(db, user, project_id)`.
   - Lists: build from `scoped_projects(user)`.
   - Gated actions: call `require(db, user, Perm.X)` from `app/access/permissions.py` (403). Add a new
     permission via a migration that inserts it and grants it, plus the `Perm` enum and reference data.
   - Commands commit; queries never commit.
4. **Route** in `app/api/<area>.py`:
   ```python
   @router.post("/projects/{project_id}/time-entries", response_model=TimeEntryOut, status_code=201)
   def log_time_route(project_id: uuid.UUID, payload: TimeEntryIn,
                      db: Session = Depends(get_db), user: User = Depends(get_current_user)):
       return log_time.handle(db, user, project_id, payload)
   ```
   No SQL in the route. Path ids are `uuid.UUID`.
   Commands set `created_by_id` / `updated_by_id` from `user.id` and log per `.claude/rules/logging.md`.
5. **Tests** (follow the `write-rbac-test` skill): allowed case, 401, out-of-scope 404, wrong-role 403, validation 422.
6. Run `docker compose run --rm -v "$PWD/backend:/app" api pytest -q`.
