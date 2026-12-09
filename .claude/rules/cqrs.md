# Architecture: lightweight CQRS (no DDD)

- **Commands** live in `backend/app/commands/`. One file per use case (`log_time.py`, `create_project.py`).
  A command: checks permission → validates → writes → commits → returns an id or small DTO.
- **Queries** live in `backend/app/queries/`. Read-only, never commit, return Pydantic DTOs.
- **Routes** in `backend/app/api/` stay thin: parse input, resolve deps, call exactly one command or query,
  return a `response_model`. **No SQL in routes.**
- Pure business logic (e.g. budget thresholds) goes in `backend/app/domain/` with no DB access.
- Same database for reads and writes. **No** event sourcing, message bus, read replicas, repositories,
  aggregates or DDD layers. Don't introduce them.
- Function signature convention: `def handle(db: Session, user: User, payload: X) -> Y`.
