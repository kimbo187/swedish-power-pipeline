"""Run the real dbt project on small made-up files and check the results."""

import shutil
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from power.cli import transform

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def database(tmp_path_factory):
    root = tmp_path_factory.mktemp("project")
    shutil.copytree(ROOT / "dbt", root / "dbt", ignore=shutil.ignore_patterns("target", "logs"))
    # Two weeks around the change to winter time, 25 October 2025, with data every 15 minutes.
    start = pd.Timestamp("2025-10-15", tz="Europe/Stockholm").tz_convert("UTC")
    end = pd.Timestamp("2025-10-30", tz="Europe/Stockholm").tz_convert("UTC")
    times = pd.date_range(start, end, freq="15min", inclusive="left")
    local = times.tz_convert("Europe/Stockholm")
    price = pd.DataFrame({"timestamp_utc": times.tz_localize(None), "day_ahead_price": 50.0})
    price.loc[local.hour == 3, "day_ahead_price"] = -2.0
    price = price[~((local.day == 20) & (local.hour == 12))]  # one missing hour
    production = pd.DataFrame(
        {
            "timestamp_utc": times.tz_localize(None),
            "nuclear": 6000.0,
            "hydro_water_reservoir": 7000.0,
            "wind_onshore": 3000.0,
            "solar": 100.0,
            "load": 15000.0,
        }
    )
    production.loc[local.day.isin([27, 28]), "nuclear"] = 5000.0
    # Counted twice, as the source did when the clocks changed in 2024.
    production.loc[(local.day == 18) & (local.hour == 2), "nuclear"] = 12000.0
    for name, frame in (("price", price), ("production", production)):
        folder = root / "data" / "raw" / name
        folder.mkdir(parents=True)
        frame.to_parquet(folder / "2025.parquet", index=False)

    # The sample has a gap on purpose, so the test that limits gaps is left out.
    (root / "dbt" / "tests" / "few_incomplete_days.sql").unlink()
    transform(root)
    with duckdb.connect(str(root / "data" / "power.duckdb"), read_only=True) as connection:
        yield connection


def test_days_follow_swedish_time_and_have_25_hours_in_october(database):
    rows = dict(
        database.sql("select date_local::varchar, price_hours from fct_power_daily").fetchall()
    )
    assert len(rows) == 15
    assert rows["2025-10-25"] == 24
    assert rows["2025-10-26"] == 25


def test_incomplete_days_have_no_average(database):
    price, nuclear = database.sql(
        "select price_eur_mwh, nuclear_mw from fct_power_daily where date_local = '2025-10-20'"
    ).fetchall()[0]
    assert price is None
    assert nuclear == 6000


def test_impossible_nuclear_output_is_left_out(database):
    hours, nuclear = database.sql(
        "select production_hours, nuclear_mw from fct_power_daily where date_local = '2025-10-18'"
    ).fetchall()[0]
    assert (hours, nuclear) == (23, None)


def test_daily_price_is_the_average_of_the_hours(database):
    price, negative = database.sql(
        "select price_eur_mwh, negative_price_hours from fct_power_daily "
        "where date_local = '2025-10-16'"
    ).fetchall()[0]
    assert price == pytest.approx((23 * 50 - 2) / 24)
    assert negative == 1


def test_days_in_a_row_become_one_nuclear_drop(database):
    rows = database.sql(
        "select start_date::varchar, end_date::varchar, days, largest_drop_mw, nuclear_min_mw "
        "from fct_nuclear_drops"
    ).fetchall()
    assert rows == [("2025-10-27", "2025-10-28", 2, 1000.0, 5000.0)]


def test_bad_data_stops_the_run_and_is_shown(tmp_path, caplog):
    shutil.copytree(ROOT / "dbt", tmp_path / "dbt", ignore=shutil.ignore_patterns("target", "logs"))
    times = pd.date_range("2025-01-01", periods=48, freq="h")
    price = pd.DataFrame({"timestamp_utc": times, "day_ahead_price": 50.0})
    price.loc[5, "day_ahead_price"] = 99999.0
    production = pd.DataFrame({"timestamp_utc": times})
    for column in ("nuclear", "hydro_water_reservoir", "wind_onshore", "solar"):
        production[column] = 5000.0
    production["load"] = 15000.0
    for name, frame in (("price", price), ("production", production)):
        folder = tmp_path / "data" / "raw" / name
        folder.mkdir(parents=True)
        frame.to_parquet(folder / "2025.parquet", index=False)
    with pytest.raises(SystemExit, match="nothing is published"):
        transform(tmp_path)
    assert "99999" in caplog.text
