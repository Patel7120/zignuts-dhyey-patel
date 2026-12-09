# Access control (most important rule in this repo)

Roles: `ADMIN`, `PM`, `MEMBER`, stored in `roles`, with their actions in `role_permissions`
(see docs/SPEC.md "RBAC"). Enforced on the backend — UI hiding is UX only.

- **Actions** are gated by permission: `app.access.permissions.require(db, user, Perm.X)` → 403.
  Never write `user.role == ...` in a command or query; check a permission.
- **Visibility** is relational and lives only in `access/scope.py`; `project.view_all` is the only
  permission allowed to widen it.

- Every read of `Project`, `ProjectMember` or `TimeEntry` MUST start from
  `app.access.scope.scoped_projects(user)` or use `get_scoped_project_or_404(db, user, project_id)`.
- **Forbidden:** `db.get(Project, ...)`, bare `select(Project)` or `select(TimeEntry)` outside `access/scope.py`.
- `scoped_projects` and `get_scoped_project_or_404` only ever return rows with `is_active = true`.
- Visibility: role holds `project.view_all` OR `created_by_id == user.id` OR
  `manager_id == user.id` OR the user is an active row in `project_members`.
  With the seeded grants: ADMIN → all; PM → created, managed or assigned; MEMBER → assigned.
- Status codes: not logged in → **401**; missing permission for the action → **403**;
  resource outside the user's scope → **404** (never reveal existence).
- `log_time` → `time.log` AND an active row in `project_members` for that project.
- `assign_manager` → `project.assign_manager`; the new manager must hold `project.be_manager`.
- `create_project` → `project.create`; the creator becomes manager if they hold `project.be_manager`.
- `add_member` → `project.add_member.any`, or `project.add_member.managed` and being its manager.
- Permission checks after scope: 404 for out-of-scope always wins over 403.
- The AI assistant may only receive data produced by `app/queries/assistant_context.py`,
  which itself is built from `scoped_projects(user)`. Never pass raw DB access or unscoped data to the LLM.
