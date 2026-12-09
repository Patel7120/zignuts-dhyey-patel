"""ORM models. Import every model here so Alembic autogenerate sees it via Base.metadata."""

from app.models.base import Base, BaseModel

__all__ = ["Base", "BaseModel"]
