import json

import numpy as np
import pandas as pd
import pytest

from power import report
from power.analysis import nuclear_effect
from power.forecast import backtest, build_features, predict_next_day, score


def test_features_only_use_information_that_was_known(daily):
    """Changing the target day, and production the day before, must not change its features."""
    day = daily.index[600]
    changed = daily.copy()
    changed.loc[day:, :] = 1e6
    changed.loc[day - pd.Timedelta(days=1), ["nuclear_mw", "wind_mw", "hydro_mw", "load_mw"]] = 1e6
    before, after = build_features(daily).loc[day], build_features(changed).loc[day]
    pd.testing.assert_series_equal(before, after)


def test_backtest_covers_each_day_once(daily):
    result = backtest(daily, test_days=60)
    assert list(result.index) == list(daily.index[-60:])
    assert result.notna().all(axis=None)


def test_backtest_needs_enough_history(daily):
    with pytest.raises(ValueError, match="days to train on"):
        backtest(daily.iloc[:300], test_days=60)


def test_score_compares_with_yesterday():
    predictions = pd.DataFrame(
        {"actual": [10.0, 20.0], "Same as yesterday": [14.0, 16.0], "Other": [11.0, 19.0]}
    )
    table = score(predictions)
    assert table.loc["Other"].to_list() == [1.0, 75.0]
    assert table.loc["Same as yesterday", "better_than_yesterday_pct"] == 0


def test_next_day_forecast(daily):
    data = daily.copy()
    data.iloc[-1, data.columns.get_loc("nuclear_mw")] = np.nan  # today is not complete
    day, price = predict_next_day(data, "Linear model")
    assert day == daily.index[-1] + pd.Timedelta(days=1)
    assert 0 < price < 100


def test_nuclear_effect_finds_the_known_answer(daily):
    effect = nuclear_effect(daily)
    assert effect.low < 10 < effect.high
    assert effect.estimate == pytest.approx(10, abs=1)


def test_report_content_is_complete(daily, tmp_path, monkeypatch):
    drops = pd.DataFrame(
        {
            "start_date": [pd.Timestamp("2025-05-01")],
            "end_date": [pd.Timestamp("2025-05-03")],
            "largest_drop_mw": [1100.0],
            "price_before": [40.0],
            "price_during": [np.nan],
        }
    )
    monkeypatch.setattr(report, "read_daily", lambda database: daily)
    monkeypatch.setattr(report, "read_drops", lambda database: drops)
    content = report.build_report(tmp_path / "unused", tmp_path / "site")
    assert len(content["weeks"]) == len(content["week_price"]) == len(content["week_nuclear"])
    assert content["drops"][0]["during"] is None
    page = (tmp_path / "site" / "index.html").read_text()
    embedded = page.split("const D = ", 1)[1].split(";\n", 1)[0]
    assert json.loads(embedded) == json.loads(json.dumps(content))
    assert (tmp_path / "site" / "daily.csv").exists()
