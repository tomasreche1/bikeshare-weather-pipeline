"""Extract step: pull raw data from the two sources.

Source 1 — Citi Bike trip files (zipped CSVs on a public S3 bucket).
Source 2 — Open-Meteo historical weather API (free, no API key).

Downloads are cached: files already on disk are not re-downloaded,
which makes pipeline re-runs fast and idempotent.
"""

import calendar
import io
import logging
import zipfile
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger(__name__)

TRIPDATA_BASE_URL = "https://s3.amazonaws.com/tripdata"

# The bucket is not perfectly consistent: most months are published as
# "JC-YYYYMM-citibike-tripdata.csv.zip" but some are ".zip" only.
FILname_PATTERNS = [
    "JC-{month}-citibike-tripdata.csv.zip",
    "JC-{month}-citibike-tripdata.zip",
]

WEATHER_API_URL = "https://archive-api.open-meteo.com/v1/archive"
WEATHER_DAILY_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "windspeed_10m_max",
]


def download_trip_zip(month: str, raw_dir: str) -> Path:
    """Download one month's trip zip (skipped if already cached locally)."""
    dest_dir = Path(raw_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Already downloaded on a previous run?
    for pattern in FILname_PATTERNS:
        cached = dest_dir / pattern.format(month=month)
        if cached.exists() and cached.stat().st_size > 0:
            logger.info("%s: using cached file %s", month, cached.name)
            return cached

    last_status = None
    for pattern in FILname_PATTERNS:
        filename = pattern.format(month=month)
        url = f"{TRIPDATA_BASE_URL}/{filename}"
        response = requests.get(url, timeout=120)
        last_status = response.status_code
        if response.status_code == 200:
            dest = dest_dir / filename
            dest.write_bytes(response.content)
            logger.info("%s: downloaded %s (%.1f MB)", month, filename,
                        len(response.content) / 1e6)
            return dest

    raise FileNotFoundError(
        f"No trip file found for month {month} "
        f"(last HTTP status {last_status}). Check the month exists at "
        f"{TRIPDATA_BASE_URL} — very recent months may not be published yet."
    )


def read_trips_from_zip(zip_path: Path) -> pd.DataFrame:
    """Read every CSV inside a trip zip into one DataFrame."""
    frames = []
    with zipfile.ZipFile(zip_path) as zf:
        csv_names = [
            n for n in zf.namelist()
            if n.lower().endswith(".csv") and not n.startswith("__MACOSX")
        ]
        if not csv_names:
            raise ValueError(f"{zip_path.name} contains no CSV files")
        for name in csv_names:
            with zf.open(name) as f:
                frames.append(pd.read_csv(io.BytesIO(f.read()), dtype=str))
    df = pd.concat(frames, ignore_index=True)
    logger.info("%s: read %d rows from %d CSV(s)",
                zip_path.name, len(df), len(csv_names))
    return df


def extract_trips(months: list[str], raw_dir: str) -> pd.DataFrame:
    """Download and read all configured months into one raw DataFrame."""
    frames = []
    for month in months:
        zip_path = download_trip_zip(month, raw_dir)
        df = read_trips_from_zip(zip_path)
        df["source_month"] = month
        frames.append(df)
    trips = pd.concat(frames, ignore_index=True)
    logger.info("Extracted %d raw trip rows across %d months",
                len(trips), len(months))
    return trips


def month_date_range(months: list[str]) -> tuple[str, str]:
    """First and last calendar date covered by the configured months."""
    months_sorted = sorted(months)
    first = months_sorted[0]
    last = months_sorted[-1]
    start_date = f"{first[:4]}-{first[4:]}-01"
    last_day = calendar.monthrange(int(last[:4]), int(last[4:]))[1]
    end_date = f"{last[:4]}-{last[4:]}-{last_day:02d}"
    return start_date, end_date


def extract_weather(months: list[str], city: dict) -> pd.DataFrame:
    """Fetch daily weather for the covered date range from Open-Meteo.

    Open-Meteo is free for non-commercial use and needs no API key.
    Data license: CC BY 4.0 (attribution in the README).
    """
    start_date, end_date = month_date_range(months)
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "start_date": start_date,
        "end_date": end_date,
        "daily": ",".join(WEATHER_DAILY_VARS),
        "timezone": city["timezone"],
    }
    response = requests.get(WEATHER_API_URL, params=params, timeout=60)
    response.raise_for_status()
    payload = response.json()

    daily = payload["daily"]
    weather = pd.DataFrame({
        "date": pd.to_datetime(daily["time"]).date,
        "temp_max_c": daily["temperature_2m_max"],
        "temp_min_c": daily["temperature_2m_min"],
        "precipitation_mm": daily["precipitation_sum"],
        "windspeed_max_kmh": daily["windspeed_10m_max"],
    })
    logger.info("Extracted %d days of weather (%s to %s)",
                len(weather), start_date, end_date)
    return weather
