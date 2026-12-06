"""Users, workspaces, membership and role definitions."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IdMixin, TimestampMixin, new_id
from app.models.enums import MemberStatus


class User(Base, IdMixin, TimestampMixin):
    __tablename__ = "users"

    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    telegram_id: Mapped[int | None] = mapped_column(Integer, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64))
    full_name: Mapped[str] = mapped_column(String(120), default="")
    language: Mapped[str] = mapped_column(String(8), default="ar")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)

    memberships: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Workspace(Base, IdMixin, TimestampMixin):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    business_type: Mapped[str] = mapped_column(String(64), default="retail")
    currency: Mapped[str] = mapped_column(String(8), default="EGP")
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Cairo")
    logo_url: Mapped[str | None] = mapped_column(String(255))
    owner_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id"), nullable=False)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    members: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )

    DEFAULT_SETTINGS = {
        "allow_negative_stock": False,
        "low_stock_alerts": True,
        "invoice_prefix": "INV",
        "invoice_footer": "شكرًا لتعاملكم معنا",
        "default_payment_method": "cash",
    }

    def setting(self, key: str, default=None):
        return (self.settings or {}).get(key, self.DEFAULT_SETTINGS.get(key, default))


class WorkspaceMember(Base, IdMixin, TimestampMixin):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_member_workspace_user"),)

    workspace_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), default="owner", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default=MemberStatus.ACTIVE, nullable=False)
    invited_by: Mapped[str | None] = mapped_column(String(32))
    joined_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="memberships", lazy="joined")
    workspace: Mapped["Workspace"] = relationship(back_populates="members")


class RoleDefinition(Base, IdMixin, TimestampMixin):
    """Workspace-level role -> permission list.

    Seeded from the code matrix on workspace creation so an owner can tune a
    role's permissions without a deploy. The owner role itself is never
    editable.
    """

    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("workspace_id", "key", name="uq_role_workspace_key"),)

    workspace_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(16), nullable=False)
    label_ar: Mapped[str] = mapped_column(String(64), nullable=False)
    permissions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PermissionCatalog(Base, IdMixin, TimestampMixin):
    """Reference list of permissions (code + Arabic label) for admin UIs."""

    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    label_ar: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="general")
