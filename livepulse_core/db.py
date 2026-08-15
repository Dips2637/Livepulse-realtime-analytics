import sqlite3
from pathlib import Path

import pandas as pd

from .config import settings


def _connect():
    """
    Open a SQLite connection with WAL mode enabled so the
    Streamlit app and the background scheduler can read/write
    the same database file at the same time without locking
    errors.
    """

    connection = sqlite3.connect(
        settings.db_path,
        timeout=10,
    )
    connection.execute("PRAGMA journal_mode=WAL;")
    return connection


def init_db():
    """
    Create the SQLite database and observations
    table if they do not already exist.
    """

    db_path = Path(settings.db_path)

    # Create the data folder if it doesn't exist
    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with _connect() as connection:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS observations (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                timestamp TEXT NOT NULL,

                source TEXT NOT NULL,

                entity TEXT NOT NULL,

                metric TEXT NOT NULL,

                value REAL,

                unit TEXT,

                extra TEXT

            )
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_observations_lookup
            ON observations (source, entity, metric, id)
            """
        )

        connection.commit()


def insert_observation(
    timestamp,
    source,
    entity,
    metric,
    value,
    unit="",
    extra=""
):
    """
    Insert one observation into the database.
    """

    with _connect() as connection:

        connection.execute(
            """
            INSERT INTO observations
            (
                timestamp,
                source,
                entity,
                metric,
                value,
                unit,
                extra
            )

            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp,
                source,
                entity,
                metric,
                value,
                unit,
                extra
            )
        )

        connection.commit()


def get_recent_history(limit=2000):
    """
    Return the most recent observations as a Pandas DataFrame,
    ordered oldest -> newest (convenient for charting).
    """

    query = """
        SELECT *
        FROM (
            SELECT *
            FROM observations
            ORDER BY id DESC
            LIMIT ?
        )
        ORDER BY id ASC
    """

    with _connect() as connection:

        df = pd.read_sql_query(
            query,
            connection,
            params=(limit,)
        )

    return df
