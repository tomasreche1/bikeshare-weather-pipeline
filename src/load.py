"""Load step: write validated data into the DuckDB warehouse and build
the marts with SQL.

DuckDB plays the role a cloud warehouse (Snowflake, BigQuery, Redshift)
would play in production — same SQL concepts, zero cost, runs locally.
"""

import logging
from pathlib import Path

import duckdb
import pandas as pd

from src.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

MARTS_SQL = PROJECT_ROOT / "sql" / "marts.sql"


def load_warehouse(trips: pd.DataFrame, weather: pd.DataFrame,
                   warehouse_path: str) -> duckdb.DuckDBPyConnection:
    """Load raw tables and build marts. Fully idempotent (safe to re-run)."""
    Path(warehouse_path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(warehouse_path)

    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")

    con.register("trips_df", trips)
    con.execute("CREATE OR REPLACE TABLE raw.trips AS SELECT * FROM trips_df;")

    con.register("weather_df", weather)
    con.execute(
        "CREATE OR REPLACE TABLE raw.daily_weather AS SELECT * FROM weather_df;"
    )

    logger.info("Loaded raw.trips (%d rows) and raw.daily_weather (%d rows)",
                len(trips), len(weather))

    # Build dimensional marts with SQL
    con.execute(MARTS_SQL.read_text(encoding="utf-8"))
    logger.info("Built marts: dim_date, dim_station, fact_trips, "
                "daily_summary + analytics views")

    # Post-load reconciliation check: no trips silently lost between layers
    raw_count = con.execute("SELECT COUNT(*) FROM raw.trips").fetchone()[0]
    fact_count = con.execute("SELECT COUNT(*) FROM marts.fact_trips").fetchone()[0]
    if raw_count != fact_count:
        raise RuntimeError(
            f"Reconciliation failed: raw.trips has {raw_count} rows but "
            f"marts.fact_trips has {fact_count}"
        )
    logger.info("Reconciliation OK: %d rows in raw == %d rows in fact",
                raw_count, fact_count)
    return con
