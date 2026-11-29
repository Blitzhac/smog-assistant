"""Create non-superuser vayu_app role so PostgreSQL strictly enforces RLS policies.

Revision ID: 0002_rls_app_role
Revises: 0001_initial_schema
"""

from alembic import op

revision = "0002_rls_app_role"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

UPGRADE_STATEMENTS = [
    """
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'vayu_app') THEN
            CREATE ROLE vayu_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
        END IF;
    END
    $$
    """,
    "GRANT USAGE ON SCHEMA public TO vayu_app",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vayu_app",
    "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO vayu_app",
    "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO vayu_app",
    "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO vayu_app",
]


def upgrade() -> None:
    for stmt in UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    op.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM vayu_app")
    op.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM vayu_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM vayu_app")