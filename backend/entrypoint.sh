#!/bin/sh
set -e

# Any explicit command (pytest, ruff, mypy, alembic revision, ...) runs as-is:
# no migrations, no server.
if [ "$#" -gt 0 ]; then
  exec "$@"
fi

alembic upgrade head
python -m app.seed # idempotent: does nothing if the demo data is already there

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
