"""Load Markdown policies into PostgreSQL."""

from pathlib import Path

from dotenv import load_dotenv
from psycopg import Error as PsycopgError

from policy_assistant.db import DatabaseConfigurationError, connect_db
from policy_assistant.loader import load_policies


def main():
    load_dotenv()
    try:
        with connect_db() as connection:
            count = load_policies(connection, Path(__file__).parent / "policies")
        print(f"Loaded {count} policy sections.")
    except (PsycopgError, DatabaseConfigurationError) as error:
        print(f"Database error: {error}")
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
