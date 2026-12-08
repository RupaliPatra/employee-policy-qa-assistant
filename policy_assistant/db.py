"""PostgreSQL connection and schema helpers."""

import os

import psycopg


class DatabaseConfigurationError(RuntimeError):
    """Raised when the database connection string is not configured."""


def connect_db():
    """Open a PostgreSQL connection using DATABASE_URL."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise DatabaseConfigurationError(
            "DATABASE_URL is missing. Set it in your environment or .env file."
        )
    return psycopg.connect(database_url)


def create_schema(connection):
    """Create the policy-section table and its full-text search index."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_sections (
                section_id TEXT PRIMARY KEY,
                policy_title TEXT NOT NULL,
                heading TEXT NOT NULL,
                content TEXT NOT NULL,
                search_vector TSVECTOR GENERATED ALWAYS AS (
                    to_tsvector(
                        'english',
                        coalesce(policy_title, '') || ' ' ||
                        coalesce(heading, '') || ' ' || content
                    )
                ) STORED
            )
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS policy_sections_search_idx
            ON policy_sections USING GIN (search_vector)
            """
        )
