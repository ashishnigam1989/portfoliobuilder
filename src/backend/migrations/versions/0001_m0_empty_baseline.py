"""Empty M0 baseline. Product tables start in M1.

Revision ID: 0001_m0_empty_baseline
Revises:
Create Date: 2026-12-20
"""

revision = "0001_m0_empty_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Expand step with no DDL. alembic_version is the only new relation."""


def downgrade() -> None:
    """Return to an unversioned database. No product objects exist to drop."""
