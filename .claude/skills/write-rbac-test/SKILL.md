---
name: write-rbac-test
description: Pattern for writing access-control tests in this repo with the seeded users and client_as fixture. Use when adding tests for any endpoint that reads or writes project data.
---

# RBAC test pattern

Seeded fixtures (see `tests/conftest.py`): `admin`, `pm_a`, `pm_b`, `member`, `project_a`, `project_b`.
`client_as(user)` returns a TestClient already logged in; `anon_client` is anonymous.
Also available: `member_b`, `make_user`, `make_project`, `add_entry`, `fixed_today`.

For every endpoint, cover:
```python
def test_requires_auth(anon_client, project_a):
    assert anon_client.get(f"/projects/{project_a.id}").status_code == 401

def test_member_cannot_see_unassigned(client_as, member, project_b):
    assert client_as(member).get(f"/projects/{project_b.id}").status_code == 404

def test_pm_cannot_see_other_pm(client_as, pm_a, project_b):
    assert client_as(pm_a).get(f"/projects/{project_b.id}").status_code == 404

def test_wrong_role_forbidden(client_as, member):
    r = client_as(member).post("/projects", json={"name": "X", "client_name": "Y", "monthly_hour_cap": 10})
    assert r.status_code == 403

def test_allowed(client_as, pm_a, project_a):
    assert client_as(pm_a).get(f"/projects/{project_a.id}").status_code == 200
```
Permission patterns (grants are rows, so test them as data):
```python
def test_scope_wins_over_permission(client_as, member, project_b):
    # member lacks project.add_member.* AND can't see B → 404, not 403
    assert client_as(member).post(f"/projects/{project_b.id}/members", json={"user_id": str(member.id)}).status_code == 404

def test_revoked_grant_takes_effect(db, client_as, pm_a):
    _revoke(db, "PM", Perm.PROJECT_CREATE)  # helper in test_permissions.py: grant.is_active = False
    r = client_as(pm_a).post("/projects", json={"name": "X", "client_name": "Y", "monthly_hour_cap": 10})
    assert r.status_code == 403
```
- Assert on lists too: out-of-scope projects must be **absent** from `GET /projects`.
- Assert responses never contain `password_hash`.
- Name tests after the rule they prove, so the test list reads like the access matrix.
