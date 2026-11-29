"""Seed Chennai and Kolkata regions.

Revision ID: 0002_seed_chennai_kolkata
Revises: 0001_initial_schema
"""

from alembic import op

revision = "0002_seed_chennai_kolkata"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO regions (code, display_name, center_geom, rule_pack)
        VALUES
          ('chennai', 'Chennai', ST_SetSRID(ST_MakePoint(80.2707, 13.0827), 4326), '{"has_grap": false}'::jsonb),
          ('kolkata', 'Kolkata', ST_SetSRID(ST_MakePoint(88.3639, 22.5726), 4326), '{"has_grap": false}'::jsonb)
        ON CONFLICT (code) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM regions WHERE code IN ('chennai', 'kolkata')")