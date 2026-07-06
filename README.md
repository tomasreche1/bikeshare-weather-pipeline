# Bike-Share Weather Pipeline

A batch ETL pipeline in **Python and SQL** that ingests real bike-share trip data from a public S3 bucket and weather data from a REST API, applies automated data-quality validation, and loads a dimensional **DuckDB** warehouse that answers business questions like *"how much ridership do we lose on a rainy day?"*

Built and verified end-to-end on **415,739 real Citi Bike trips** (Jersey City, Jan–Jun 2026).

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        S3["Citi Bike trip files<br/>(public S3 bucket, zipped CSVs)"]
        API["Open-Meteo REST API<br/>(daily weather, no key needed)"]
    end
    subgraph "Python ETL (src/)"
        E[extract.py<br/>download + cache] --> V[validate.py<br/>5 data-quality rules,<br/>itemized reject report]
        V --> T[transform.py<br/>derive date/hour/weekday]
    end
    subgraph "DuckDB warehouse (SQL)"
        RAW[(raw.trips<br/>raw.daily_weather)] --> MARTS[(marts:<br/>fact_trips, dim_date,<br/>dim_station, daily_summary)]
        MARTS --> VIEWS[/analytics views:<br/>weather impact, hourly<br/>profile, top stations/]
    end
    S3 --> E
    API --> E
    T --> RAW
    MARTS --> QC{{row-count<br/>reconciliation}}
```

## Skills demonstrated

| Skill | Where it's demonstrated |
|---|---|
| Data pipelines for analytics & reporting | `src/pipeline.py` orchestrates extract → validate → transform → load → analyze |
| ETL from **multiple sources** | Two extraction patterns: bulk files from S3 (`extract_trips`) + REST API (`extract_weather`) |
| Python for cleansing, validation, transformation | `src/validate.py` (5 quality rules, itemized reject counts), `src/transform.py` |
| SQL | `sql/marts.sql` builds the dimensional model and analytics views in pure SQL |
| Loading into a data platform | DuckDB warehouse with `raw` and `marts` schemas (free local stand-in for Snowflake/BigQuery — same SQL concepts) |
| Preparing datasets for downstream teams | `marts.daily_summary` is a documented, analyst-ready table joining ridership and weather |
| Batch processing | Idempotent runs (cached downloads, `CREATE OR REPLACE` tables) — safe to schedule daily |
| Data quality & reliability | Schema check, dedup, timestamp/duration/geo validation, post-load row-count reconciliation, JSON quality report |

## Data sources & licenses

- **[Citi Bike system data](https://citibikenyc.com/system-data)** — real monthly trip files published by Lyft on the public S3 bucket `s3.amazonaws.com/tripdata`, used under the [Citi Bike Data Use Policy](https://citibikenyc.com/data-sharing-policy). This project uses the Jersey City files (1–4 MB/month); the full-NYC files (~1 GB/month) work with the same pipeline by changing the filename prefix in `src/extract.py`.
- **[Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)** — free, no API key, data licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Weather data by Open-Meteo.com.

No credentials, accounts, or paid services are needed to run this project.

## Setup & run

Requires Python 3.10+.

```bash
git clone https://github.com/tomasreche1/bikeshare-weather-pipeline.git
cd bikeshare-weather-pipeline

python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

pytest                          # 8 unit tests should pass
python -m src.pipeline          # full run: ~15 MB download, finishes in under a minute
```

Months, city coordinates, and validation thresholds are configured in `config.yaml` — e.g. `python -m src.pipeline --months 202605 202606` runs a smaller slice.

## Sample output (real run, 2026-07-06)

```
Validation: 415739 rows in -> 412845 rows out (0.70% rejected)
  rejected_duplicate_ride_id:      18
  rejected_implausible_duration:  336
  rejected_out_of_area_coords:   2540
Reconciliation OK: 412845 rows in raw == 412845 rows in fact

--- Weather impact on ridership ---
day_type      days  avg_daily_rides  avg_temp_max_C
Dry           121   2332             13.2
Rainy (>1mm)  60    2178             16.1

--- Busiest weekday hours (commute check) ---
hour_of_day  rides
17           34436
18           32009
8            24787
```

Findings from the warehouse: rainy days average ~7% fewer rides *despite* being warmer on average (rain concentrates in spring); usage peaks at the 8am and 5–6pm commutes; and Grove St PATH — the main commuter rail connection — is by far the busiest origin station.

## Honest notes

- **DuckDB stands in for a cloud warehouse.** The SQL modeling (schemas, dimensional tables, views, idempotent rebuilds) transfers directly to Snowflake/BigQuery/Redshift; what's missing is cloud-specific ops (warehouses/credits, IAM).
- **Batch scheduling is simulated, not managed.** The pipeline is idempotent and re-runnable — production would wrap it in Airflow/cron rather than change the code.
- The source data is real and unmodified; rejected rows are counted and explained, never silently dropped.

## What I'd do next

1. **Orchestration:** wrap the steps in a local Airflow DAG with retries and alerting
2. **Incremental loads:** only ingest months not yet in the warehouse instead of full rebuilds
3. **dbt** for the SQL layer, with schema tests and documentation
4. **Near-real-time:** poll Citi Bike's live GBFS station-status feed into a streaming-style table
5. **A BI dashboard** (Tableau/Metabase) on top of `marts.daily_summary`
