from datetime import UTC, datetime
from unittest.mock import Mock

import pandas as pd
import pytest
from conftest import api_payload

from power import ingest

PRODUCTION = {name: [1.0] for name in ingest.REQUIRED["production"]}


def test_parse_converts_local_time_to_utc():
    times = pd.date_range("2026-03-28 23:00", periods=4, freq="h", tz="UTC")
    frame = ingest.parse(api_payload(times, {"day_ahead_price": [1, 2, 3, 4]}), "price")
    assert list(frame["timestamp_utc"]) == list(times.tz_localize(None))
    assert list(frame["day_ahead_price"]) == [1, 2, 3, 4]


def test_parse_stops_when_the_licence_or_a_column_has_changed():
    times = pd.date_range("2026-01-01", periods=1, tz="UTC")
    with pytest.raises(ValueError, match="licence"):
        ingest.parse(api_payload(times, {"day_ahead_price": [1]}, "private use only"), "price")
    with pytest.raises(ValueError, match="nuclear"):
        payload = api_payload(times, {k: v for k, v in PRODUCTION.items() if k != "nuclear"})
        ingest.parse(payload, "production")


def test_request_waits_when_the_api_is_busy(monkeypatch):
    busy = Mock(status_code=429, headers={"Retry-After": "7"})
    done = Mock(status_code=200, json=lambda: {"ok": True})
    waits = []
    monkeypatch.setattr(ingest.requests, "get", Mock(side_effect=[busy, done]))
    monkeypatch.setattr(ingest.time, "sleep", waits.append)
    assert ingest.get_json("https://example.com", {}) == {"ok": True}
    assert waits == [8]


def test_only_missing_years_and_the_current_year_are_downloaded(tmp_path, monkeypatch):
    requested = []

    def answer(url, params):
        requested.append((url.rsplit("/", 1)[1], params["start"], params["end"]))
        times = pd.date_range(params["start"], periods=1, tz="UTC")
        values = {"day_ahead_price": [1.0]} if url.endswith("price") else PRODUCTION
        return api_payload(times, values)

    monkeypatch.setattr(ingest, "get_json", answer)
    monkeypatch.setattr(ingest, "FIRST_YEAR", 2025)
    ingest.download(tmp_path, datetime(2026, 3, 1, tzinfo=UTC))
    assert len(requested) == 4
    requested.clear()
    ingest.download(tmp_path, datetime(2026, 3, 2, tzinfo=UTC))
    assert requested == [
        ("price", "2026-01-01", "2026-03-02"),
        ("public_power", "2026-01-01", "2026-03-02"),
    ]
