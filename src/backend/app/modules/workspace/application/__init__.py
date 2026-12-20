"""Application facade. Sibling modules import this layer, not ORM models."""

from app.modules.workspace.application.service import purge_due_workspaces

__all__ = ["purge_due_workspaces"]
