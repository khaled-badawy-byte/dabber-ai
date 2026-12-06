"""Request context: who is acting, inside which workspace, with what rights."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.permissions import Permission
from app.models.user import User, Workspace, WorkspaceMember


@dataclass
class Ctx:
    session: Session
    user: User
    workspace: Workspace
    member: WorkspaceMember
    permissions: frozenset[Permission]

    @property
    def user_id(self) -> str:
        return self.user.id

    @property
    def workspace_id(self) -> str:
        return self.workspace.id

    @property
    def role(self) -> str:
        return self.member.role

    def can(self, permission: Permission | str) -> bool:
        try:
            return Permission(str(permission)) in self.permissions
        except ValueError:
            return False
