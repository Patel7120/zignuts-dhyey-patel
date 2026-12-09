# Testing rules

- pytest against a **real Postgres** test database (`TEST_DATABASE_URL`), never SQLite.
- Each test runs inside a transaction that is rolled back.
- Fixtures seed: `admin`, `pm_a`, `pm_b`, `member`; Project A (managed by pm_a, member assigned),
  Project B (managed by pm_b). Use `client_as(user)` to get a logged-in TestClient.
- conftest creates the schema, then calls `install_reference_data(db)`: roles, permissions and grants
  are reference data, so tests need them before any user row.
- "Today" is pinned by a `fixed_today` fixture, patched in every module that imported it.
- Every new endpoint needs at least: one allowed case, one 401, and one 403/404 out-of-scope case.
- Assistant scope is tested without calling the LLM: assert on the output of `assistant_context(user)`.
  Provider wiring is tested with fake SDK client classes (monkeypatched), never the network.
- Run: `docker compose run --rm -v "$PWD/backend:/app" api pytest -q`.
- Never weaken an assertion, add `skip`, or change expected status codes to make a test pass. Ask first.
