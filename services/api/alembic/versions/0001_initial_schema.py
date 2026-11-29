"""Initial schema: PostGIS, pgvector, regions, households with RLS, partitioned air_readings, api_usage, knowledge_chunks.

Revision ID: 0001_initial_schema
"""

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE_STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS postgis",
    "CREATE EXTENSION IF NOT EXISTS vector",
    """
    CREATE TABLE IF NOT EXISTS regions (
        code TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        center_geom geometry(Point, 4326) NOT NULL,
        rule_pack JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    INSERT INTO regions (code, display_name, center_geom, rule_pack)
    VALUES
      ('delhi_ncr', 'Delhi NCR', ST_SetSRID(ST_MakePoint(77.2167, 28.6315), 4326), '{"has_grap": true}'::jsonb),
      ('mumbai', 'Mumbai', ST_SetSRID(ST_MakePoint(72.8777, 19.0760), 4326), '{"has_grap": false}'::jsonb),
      ('bengaluru', 'Bengaluru', ST_SetSRID(ST_MakePoint(77.5946, 12.9716), 4326), '{"has_grap": false}'::jsonb),
      ('kochi', 'Kochi', ST_SetSRID(ST_MakePoint(76.2673, 9.9312), 4326), '{"has_grap": false}'::jsonb)
    ON CONFLICT (code) DO NOTHING
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS households (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        region_code TEXT NOT NULL REFERENCES regions(code),
        h3_cell TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS household_members (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
        age_band TEXT NOT NULL,
        health_flags_encrypted BYTEA,
        parental_consent BOOLEAN NOT NULL DEFAULT FALSE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS home_profile (
        household_id UUID PRIMARY KEY REFERENCES households(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        home_type TEXT NOT NULL DEFAULT 'apartment',
        cooking_fuel TEXT NOT NULL DEFAULT 'lpg',
        has_purifier BOOLEAN NOT NULL DEFAULT FALSE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS commute_profile (
        household_id UUID PRIMARY KEY REFERENCES households(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        mode TEXT NOT NULL DEFAULT 'car_petrol',
        roundtrip_km DOUBLE PRECISION NOT NULL DEFAULT 16.0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alert_preferences (
        household_id UUID PRIMARY KEY REFERENCES households(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        aqi_threshold INTEGER NOT NULL DEFAULT 250,
        quiet_start_hour INTEGER NOT NULL DEFAULT 22,
        quiet_end_hour INTEGER NOT NULL DEFAULT 7,
        fcm_token TEXT,
        alerts_enabled BOOLEAN NOT NULL DEFAULT TRUE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS consents (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        purpose TEXT NOT NULL,
        granted BOOLEAN NOT NULL,
        recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "ALTER TABLE households ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE household_members ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE home_profile ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE commute_profile ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE alert_preferences ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE consents ENABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS households_isolation ON households",
    "CREATE POLICY households_isolation ON households USING (user_id = current_setting('app.current_user_id', true))",
    "DROP POLICY IF EXISTS members_isolation ON household_members",
    "CREATE POLICY members_isolation ON household_members USING (user_id = current_setting('app.current_user_id', true))",
    "DROP POLICY IF EXISTS home_isolation ON home_profile",
    "CREATE POLICY home_isolation ON home_profile USING (user_id = current_setting('app.current_user_id', true))",
    "DROP POLICY IF EXISTS commute_isolation ON commute_profile",
    "CREATE POLICY commute_isolation ON commute_profile USING (user_id = current_setting('app.current_user_id', true))",
    "DROP POLICY IF EXISTS alerts_isolation ON alert_preferences",
    "CREATE POLICY alerts_isolation ON alert_preferences USING (user_id = current_setting('app.current_user_id', true))",
    "DROP POLICY IF EXISTS consents_isolation ON consents",
    "CREATE POLICY consents_isolation ON consents USING (user_id = current_setting('app.current_user_id', true))",
    """
    CREATE TABLE IF NOT EXISTS air_readings (
        h3_cell TEXT NOT NULL,
        observed_at TIMESTAMPTZ NOT NULL,
        source TEXT NOT NULL,
        pm25 DOUBLE PRECISION NOT NULL,
        pm10 DOUBLE PRECISION,
        aqi INTEGER NOT NULL,
        PRIMARY KEY (h3_cell, observed_at, source)
    ) PARTITION BY RANGE (observed_at)
    """,
    "CREATE TABLE IF NOT EXISTS air_readings_default PARTITION OF air_readings DEFAULT",
    """
    CREATE TABLE IF NOT EXISTS api_usage (
        id BIGSERIAL PRIMARY KEY,
        provider TEXT NOT NULL,
        h3_cell TEXT NOT NULL,
        called_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        http_status INTEGER NOT NULL DEFAULT 200
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS knowledge_chunks (
        id TEXT PRIMARY KEY,
        source TEXT NOT NULL,
        audience TEXT NOT NULL,
        content TEXT NOT NULL,
        embedding vector(768),
        published_date DATE
    )
    """,
]


def upgrade() -> None:
    for stmt in UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    op.execute(
        "DROP TABLE IF EXISTS knowledge_chunks, api_usage, air_readings, consents, "
        "alert_preferences, commute_profile, home_profile, household_members, "
        "households, users, regions CASCADE"
    )