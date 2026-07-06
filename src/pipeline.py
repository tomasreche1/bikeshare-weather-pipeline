"""Pipeline orchestrator — run the whole ETL end to end:

    python -m src.pipeline            # all months from config.yaml
    python -m src.pipeline --months 202605 202606   # override

Steps: EXTRACT (S3 files + weather API) -> VALIDATE -> TRANSFORM
       -> LOAD (DuckDB warehouse + SQL marts) -> ANALYZE (sample queries)
"""

import argparse
import json
import logging
from pathlib import Path

from src.config import load_config
from src.extract import extract_trips, extract_weather
from src.load import load_warehouse
from src.transform import transform_trips
from src.validate import validate_trips, validate_weather

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("pipeline")


def print_table(title: str, rows: list[tuple], headers: list[str]) -> None:
    """Small helper to print query results readably in the terminal."""
    print(f"\n--- {title} ---")
    widths = [
        max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(str(h))
        for i, h in enumerate(headers)
    ]
    print("  ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    for r in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))


def run(months_override: list[str] | None = None) -> None:
    cfg = load_config()
    months = months_override or cfg["months"]

    logger.info("=== EXTRACT ===")
    trips_raw = extract_trips(months, cfg["paths"]["raw_dir"])
    weather = extract_weather(months, cfg["city"])

    logger.info("=== VALIDATE ===")
    trips_valid, quality_report = validate_trips(trips_raw, cfg["validation"])
    quality_report.update(validate_weather(weather))

    logger.info("=== TRANSFORM ===")
    trips = transform_trips(trips_valid)

    logger.info("=== LOAD ===")
    con = load_warehouse(trips, weather, cfg["paths"]["warehouse"])

    # Persist the data-quality report next to the warehouse
    report_path = Path(cfg["paths"]["quality_report"])
    report_path.write_text(json.dumps(quality_report, indent=2), encoding="utf-8")
    logger.info("Quality report written to %s", report_path)

    logger.info("=== ANALYZE (sample queries) ===")
    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE — data-quality report:")
    print(json.dumps(quality_report, indent=2))

    rows = con.execute("""
        SELECT COUNT(*), MIN(date_key), MAX(date_key)
        FROM marts.fact_trips
    """).fetchall()
    print_table("Warehouse contents", rows,
                ["total_trips", "first_day", "last_day"])

    rows = con.execute("""
        SELECT CASE WHEN is_rainy_day THEN 'Rainy (>1mm)' ELSE 'Dry' END,
               days, avg_daily_rides, avg_temp_max_c
        FROM marts.v_weather_impact ORDER BY 1
    """).fetchall()
    print_table("Weather impact on ridership", rows,
                ["day_type", "days", "avg_daily_rides", "avg_temp_max_C"])

    rows = con.execute(
        "SELECT station_name, departures FROM marts.v_top_stations LIMIT 5"
    ).fetchall()
    print_table("Top 5 origin stations", rows, ["station", "departures"])

    rows = con.execute("""
        SELECT start_hour, SUM(rides) AS rides
        FROM marts.v_hourly_profile
        WHERE NOT is_weekend
        GROUP BY start_hour ORDER BY rides DESC LIMIT 3
    """).fetchall()
    print_table("Busiest weekday hours (commute check)", rows,
                ["hour_of_day", "rides"])

    con.close()
    print(f"\nWarehouse ready at: {cfg['paths']['warehouse']}")
    print("Open it with:  python -c \"import duckdb; "
          "print(duckdb.connect('data/warehouse.duckdb')"
          ".execute('SELECT * FROM marts.daily_summary LIMIT 5').df())\"")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bike-share weather ETL pipeline")
    parser.add_argument("--months", nargs="+", default=None,
                        help="Override months from config.yaml, e.g. 202605 202606")
    args = parser.parse_args()
    run(args.months)
