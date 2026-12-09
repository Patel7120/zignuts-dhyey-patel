---
description: Run backend tests and diagnose failures
---
Run `docker compose run --rm -v "$PWD/backend:/app" api pytest -q`. Group failures by root cause. For each, say whether the
app or the test is wrong and propose the minimal fix. Do not apply fixes, and never weaken an
assertion, until I confirm.
