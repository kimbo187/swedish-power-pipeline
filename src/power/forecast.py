"""Forecast tomorrow's average price in SE4 and measure how good the forecast is.

Day-ahead prices for a day are set at noon the day before. The forecast is meant to be made
before that, so it only uses what is known then: prices up to the day before, and production
and consumption up to two days before.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

TEST_DAYS = 365
MIN_TRAIN_DAYS = 365
DRIVERS = ["nuclear_mw", "wind_mw", "hydro_mw", "load_mw"]


def build_features(daily: pd.DataFrame) -> pd.DataFrame:
    """Create features for each day in ``daily``, which is indexed by date without gaps."""
    price = daily["price_eur_mwh"]
    features = pd.DataFrame(index=daily.index)
    for lag in (1, 2, 7):
        features[f"price_lag_{lag}"] = price.shift(lag)
    features["price_mean_7"] = price.shift(1).rolling(7).mean()
    features["price_mean_28"] = price.shift(1).rolling(28).mean()
    for column in DRIVERS:
        features[f"{column}_lag_2"] = daily[column].shift(2)
        features[f"{column}_mean_7"] = daily[column].shift(2).rolling(7).mean()
    day = daily.index.day_of_year.to_numpy()
    features["season_sin"] = np.sin(2 * np.pi * day / 365.25)
    features["season_cos"] = np.cos(2 * np.pi * day / 365.25)
    for weekday in range(6):
        features[f"weekday_{weekday}"] = (daily.index.day_of_week == weekday).astype(int)
    return features


def models() -> dict:
    return {
        "Linear model": make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-1, 4, 20))),
        "Gradient boosting": HistGradientBoostingRegressor(
            loss="absolute_error",
            max_iter=300,
            learning_rate=0.04,
            max_leaf_nodes=8,
            random_state=0,
        ),
    }


def backtest(daily: pd.DataFrame, test_days: int = TEST_DAYS) -> pd.DataFrame:
    """Predict each of the last ``test_days`` days with models trained on earlier days only.

    The models are trained again at the start of each month, as they would be in real use.
    """
    features, price = build_features(daily), daily["price_eur_mwh"]
    usable = features.notna().all(axis=1) & price.notna()
    test = daily.index[usable][-test_days:]

    parts = []
    for _, days in test.to_series().groupby(test.to_period("M")):
        train = usable & (daily.index < days.iloc[0])
        if train.sum() < MIN_TRAIN_DAYS:
            raise ValueError(f"Only {train.sum()} days to train on before {days.iloc[0].date()}")
        result = pd.DataFrame({"actual": price[days.index]})
        result["Same as yesterday"] = features.loc[days.index, "price_lag_1"]
        result["Same as a week ago"] = features.loc[days.index, "price_lag_7"]
        for name, model in models().items():
            model.fit(features[train], price[train])
            result[name] = model.predict(features.loc[days.index])
        parts.append(result)
    return pd.concat(parts)


def score(predictions: pd.DataFrame) -> pd.DataFrame:
    """Mean absolute error per method in EUR/MWh, best first."""
    errors = predictions.drop(columns="actual").sub(predictions["actual"], axis=0).abs()
    table = errors.mean().rename("mae").to_frame().sort_values("mae")
    naive = table.loc["Same as yesterday", "mae"]
    table["better_than_yesterday_pct"] = (1 - table["mae"] / naive) * 100
    return table


def predict_next_day(daily: pd.DataFrame, method: str) -> tuple[pd.Timestamp, float] | None:
    """Predict the first day without a published price."""
    last = daily["price_eur_mwh"].last_valid_index()
    target = last + pd.Timedelta(days=1)
    extended = daily.reindex(pd.date_range(daily.index[0], target))
    features = build_features(extended)
    if features.loc[[target]].isna().any(axis=None):
        return None
    if method == "Same as yesterday":
        return target, float(features.loc[target, "price_lag_1"])
    if method == "Same as a week ago":
        return target, float(features.loc[target, "price_lag_7"])
    usable = features.notna().all(axis=1) & extended["price_eur_mwh"].notna()
    model = models()[method].fit(features[usable], extended.loc[usable, "price_eur_mwh"])
    return target, float(model.predict(features.loc[[target]])[0])
