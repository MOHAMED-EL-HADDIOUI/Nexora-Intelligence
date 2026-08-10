-- Nexora Intelligence Database Initialization Script
-- This script runs when the PostgreSQL container starts for the first time

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Create custom types
DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('user', 'admin', 'superuser');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE workspace_member_role AS ENUM ('owner', 'admin', 'editor', 'viewer');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE data_source_type AS ENUM (
        'postgresql', 'mysql', 'sqlite', 'snowflake',
        'bigquery', 'redshift', 'csv', 'excel',
        'google_sheets', 'rest_api'
    );
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE widget_type AS ENUM ('chart', 'table', 'metric', 'text', 'filter', 'image');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE chart_type AS ENUM (
        'line', 'bar', 'area', 'pie', 'donut',
        'scatter', 'heatmap', 'table', 'metric',
        'funnel', 'gauge'
    );
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- Create indexes for better performance
-- These will be created by migrations, but we can pre-create some
-- The actual table creation is handled by Alembic migrations

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE nexora TO nexora;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO nexora;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO nexora;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO nexora;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO nexora;