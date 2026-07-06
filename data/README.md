# Data directory

Raw data is **not committed to Git** — the pipeline downloads everything
automatically on first run (about 15 MB total for the default six months).

| What lands here | Source | How |
|---|---|---|
| `raw/JC-YYYYMM-citibike-tripdata*.zip` | [Citi Bike system data](https://citibikenyc.com/system-data), public S3 bucket `s3.amazonaws.com/tripdata` | Downloaded by `src/extract.py` (cached — re-runs don't re-download) |
| `warehouse.duckdb` | Built locally | Created by `src/load.py` |
| `quality_report.json` | Built locally | Written by `src/pipeline.py` |

Weather data comes from the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)
at run time and is stored directly in the warehouse (no files on disk).

**Licenses:** Citi Bike data per the [Citi Bike Data Use Policy](https://citibikenyc.com/data-sharing-policy);
weather data © Open-Meteo, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
