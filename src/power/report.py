"""Build the public report: one HTML page and the daily data as CSV."""

import json
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

import duckdb
import pandas as pd

from power.analysis import nuclear_effect
from power.forecast import backtest, predict_next_day, score


def read_daily(database: Path) -> pd.DataFrame:
    """Read the daily table with one row per day and the date as index."""
    with duckdb.connect(str(database), read_only=True) as connection:
        daily = connection.sql("select * from fct_power_daily order by date_local").df()
    daily["date_local"] = pd.to_datetime(daily["date_local"])
    return daily.set_index("date_local").asfreq("D")


def read_drops(database: Path) -> pd.DataFrame:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.sql("select * from fct_nuclear_drops order by start_date desc").df()


def _numbers(series: pd.Series, digits: int = 1) -> list[float | None]:
    return [None if pd.isna(value) else round(float(value), digits) for value in series]


def by_year(daily: pd.DataFrame) -> list[dict]:
    grouped = daily.groupby(daily.index.year)
    return [
        {
            "year": int(year),
            "days": int(days["price_eur_mwh"].count()),
            "price": round(float(days["price_eur_mwh"].mean()), 1),
            "negative_hours": int(days["negative_price_hours"].sum()),
            "nuclear_gw": round(float(days["nuclear_mw"].mean()) / 1000, 2),
        }
        for year, days in grouped
    ]


def build_content(daily: pd.DataFrame, drops: pd.DataFrame) -> dict:
    """Collect everything that the page shows."""
    predictions = backtest(daily)
    scores = score(predictions)
    best = scores.index[0]
    forecast = predict_next_day(daily, best)
    last_price = daily["price_eur_mwh"].last_valid_index()
    year = daily.loc[last_price - pd.Timedelta(days=364) : last_price]
    weekly = daily[["price_eur_mwh", "nuclear_mw"]].resample("W-SUN", label="left").mean()
    weekly = weekly[daily["price_eur_mwh"].resample("W-SUN", label="left").count() == 7]

    return {
        "updated": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "first_day": daily.index[0].strftime("%Y-%m-%d"),
        "last_price_day": last_price.strftime("%Y-%m-%d"),
        "last_price": round(float(daily.loc[last_price, "price_eur_mwh"]), 1),
        "year_average": round(float(year["price_eur_mwh"].mean()), 1),
        "year_negative_hours": int(year["negative_price_hours"].sum()),
        "forecast": forecast
        and {"day": forecast[0].strftime("%Y-%m-%d"), "price": round(forecast[1], 1)},
        "effect": {k: round(float(v), 1) for k, v in asdict(nuclear_effect(daily)).items()},
        "best": best,
        "scores": [
            {"method": name, **{k: round(float(v), 1) for k, v in row.items()}}
            for name, row in scores.iterrows()
        ],
        "test_period": [predictions.index[i].strftime("%Y-%m-%d") for i in (0, -1)],
        "weeks": [d.strftime("%Y-%m-%d") for d in weekly.index + pd.Timedelta(days=1)],
        "week_price": _numbers(weekly["price_eur_mwh"]),
        "week_nuclear": _numbers(weekly["nuclear_mw"] / 1000, 2),
        "drops": [
            {
                "start": row.start_date.strftime("%Y-%m-%d"),
                "end": row.end_date.strftime("%Y-%m-%d"),
                "drop_mw": round(row.largest_drop_mw),
                "before": _numbers(pd.Series([row.price_before]))[0],
                "during": _numbers(pd.Series([row.price_during]))[0],
            }
            for row in drops.head(10).itertuples()
        ],
        "drop_count": len(drops),
        "years": by_year(daily),
    }


def build_report(database: Path, site: Path) -> dict:
    daily = read_daily(database)
    content = build_content(daily, read_drops(database))
    site.mkdir(parents=True, exist_ok=True)
    template = files("power").joinpath("report.html").read_text(encoding="utf-8")
    page = template.replace("__CONTENT__", json.dumps(content).replace("</", "<\\/"))
    (site / "index.html").write_text(page, encoding="utf-8")
    daily.round(2).to_csv(site / "daily.csv")
    return content
