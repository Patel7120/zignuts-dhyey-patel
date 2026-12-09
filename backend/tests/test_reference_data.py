"""app/access/permissions.py must stay in step with the RBAC migration (.claude/rules/database.md).

The migration freezes the reference data that real databases get; permissions.py carries the
same values as constants (Perm, ROLES, PERMISSIONS, GRANTS) and install_reference_data() puts
them into test databases. If either side changes alone, these tests fail.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.permissions import GRANTS, PERMISSIONS, ROLES, Perm
from app.models import Permission, Role, RoleModel, RolePermission

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


@pytest.fixture(scope="module")
def migration() -> ModuleType:
    """The RBAC migration module, loaded from its file (it imports no app code)."""
    candidates = [
        path for path in VERSIONS.glob("*.py") if "GRANTS = [" in path.read_text(encoding="utf-8")
    ]
    assert len(candidates) == 1, f"expected exactly one migration with GRANTS, found {candidates}"
    spec = importlib.util.spec_from_file_location("rbac_migration", candidates[0])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- Constants vs migration ---------------------------------------------------------------------


def test_permission_codes_match_migration(migration: ModuleType) -> None:
    assert {p["code"] for p in migration.PERMISSIONS} == {perm.value for perm in Perm}


def test_permission_descriptions_match_migration(migration: ModuleType) -> None:
    assert {p["code"]: p["description"] for p in migration.PERMISSIONS} == {
        perm.value: description for perm, description in PERMISSIONS.items()
    }


def test_roles_match_migration(migration: ModuleType) -> None:
    assert {r["code"]: (r["name"], r["description"]) for r in migration.ROLES} == {
        role.value: name_and_description for role, name_and_description in ROLES.items()
    }
    assert {r["code"] for r in migration.ROLES} == {role.value for role in Role}


def test_grants_match_migration(migration: ModuleType) -> None:
    migration_grants = {(role, perm) for _, role, perm in migration.GRANTS}
    assert len(migration_grants) == len(migration.GRANTS), "duplicate grant in the migration"
    assert migration_grants == {
        (role.value, perm.value) for role, perms in GRANTS.items() for perm in perms
    }


def test_grant_counts_match_spec() -> None:
    """docs/SPEC.md RBAC table: ADMIN 7, PM 6, MEMBER 2."""
    assert {role.value: len(perms) for role, perms in GRANTS.items()} == {
        "ADMIN": 7,
        "PM": 6,
        "MEMBER": 2,
    }


def test_every_permission_is_described() -> None:
    assert set(PERMISSIONS) == set(Perm)


# --- What install_reference_data put in the test database ---------------------------------------


def test_installed_reference_data_matches_constants(db: Session) -> None:
    roles = {r.code: (r.name, r.description, r.is_active) for r in db.scalars(select(RoleModel))}
    assert roles == {role.value: (*nd, True) for role, nd in ROLES.items()}

    perms = {p.code: (p.description, p.is_active) for p in db.scalars(select(Permission))}
    assert perms == {perm.value: (d, True) for perm, d in PERMISSIONS.items()}

    installed = set(
        db.execute(
            select(RoleModel.code, Permission.code)
            .join(RolePermission, RolePermission.role_id == RoleModel.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(RolePermission.is_active)
        ).all()
    )
    assert installed == {
        (role.value, perm.value) for role, perms in GRANTS.items() for perm in perms
    }
