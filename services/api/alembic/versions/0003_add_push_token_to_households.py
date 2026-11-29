"""Add expo_push_token to households.

Revision ID: 0003_add_push_token_to_households
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_add_push_token"
down_revision = ("0002_rls_app_role", "0002_seed_chennai_kolkata")  # Replace with the exact ID (or tuple of IDs) from `alembic heads`
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("households", sa.Column("expo_push_token", sa.Text(), nullable=True))
    op.add_column(
        "households",
        sa.Column("push_token_updated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("households", "push_token_updated_at")
    op.drop_column("households", "expo_push_token")