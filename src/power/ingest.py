"""Download prices and production from the Energy-Charts API.

The API is free and needs no key, but allows about two requests per minute. Each year is
therefore one request and one file, and finished years are only downloaded once.
"""

import logging
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger(__name__)

API = "https://api.energy-charts.info/v2"
FIRST_YEAR = 2023
PRICE_ZONE = "SE4"
REQUIRED = {
    "price": ["day_ahead_price"],
    "production": ["nuclear", "hydro_water_reservoir", "wind_onshore", "solar", "load"],
}
REQUESTS = {
    "price": ("price", {"bzn": PRICE_ZONE}),
    "production": ("public_power", {"country": "se"}),
}


def get_json(url: str, params: dict, attempts: int = 8) -> dict:
    """Fetch JSON. Waits when the API asks for it, and retries temporary errors."""
    for attempt in range(1, attempts + 1):
        response = requests.get(url, params=params, timeout=180)
        if response.status_code == 429 or response.status_code >= 500:
            try:
                wait = int(response.headers.get("Retry-After", ""))
            except ValueError:
                wait = 35
            logger.info("HTTP %s, waiting %s s (%s)", response.status_code, wait, attempt)
            time.sleep(min(wait, 300) + 1)
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError(f"No answer from {url} after {attempts} attempts")


def parse(payload: dict, dataset: str) -> pd.DataFrame:
    """Turn an API response into one row per time step, with time in UTC."""
    if "CC BY 4.0" not in (payload.get("license") or ""):
        raise ValueError(f"The licence does not allow publishing: {payload.get('license')!r}")
    frame = pd.DataFrame([record["values"] for record in payload["data"]])
    missing = set(REQUIRED[dataset]) - set(frame.columns)
    if missing:
        raise ValueError(f"The {dataset} data has no column {sorted(missing)}")
    frame = frame[REQUIRED[dataset]].apply(pd.to_numeric)
    timestamps = [record["timestamp"] for record in payload["data"]]
    frame.insert(0, "timestamp_utc", pd.to_datetime(timestamps, utc=True).tz_localize(None))
    return frame


def is_final(year: int, now: datetime) -> bool:
    """A year is final one week into the next, because late values can be corrected."""
    return now >= datetime(year + 1, 1, 8, tzinfo=UTC)


def download(raw: Path, today: datetime | None = None) -> None:
    """Download what is missing. A year that is not final is always downloaded again."""
    now = today or datetime.now(UTC)
    for dataset, (endpoint, params) in REQUESTS.items():
        folder = raw / dataset
        folder.mkdir(parents=True, exist_ok=True)
        for year in range(FIRST_YEAR, now.year + 1):
            target = folder / f"{year}.parquet"
            if target.exists() and is_final(year, now):
                continue
            end = min(f"{year}-12-31", now.strftime("%Y-%m-%d"))
            period = {"start": f"{year}-01-01", "end": end}
            frame = parse(get_json(f"{API}/{endpoint}", {**params, **period}), dataset)
            frame.to_parquet(target, index=False)
            logger.info("%s %s: %d rows", dataset, year, len(frame))
