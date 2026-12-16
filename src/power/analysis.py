"""How does the price in SE4 move with nuclear output?

A regression on daily data compares days within the same month, and takes wind, consumption
and weekday into account. It shows a statistical association, not a proven cause: reactors
can also reduce output because prices are low, and maintenance is planned for cheap seasons.
"""

from dataclasses import dataclass

import pandas as pd
import statsmodels.api as sm


@dataclass(frozen=True)
class NuclearEffect:
    """Price change in EUR/MWh when nuclear output is 1 GW lower, with a 95 % interval."""

    estimate: float
    low: float
    high: float
    days: int


def nuclear_effect(daily: pd.DataFrame) -> NuclearEffect:
    data = daily.dropna(subset=["price_eur_mwh", "nuclear_mw", "wind_mw", "load_mw"])
    regressors = data[["nuclear_mw", "wind_mw", "load_mw"]] / 1000
    month = pd.get_dummies(data.index.to_period("M").astype(str), drop_first=True, dtype=float)
    weekday = pd.get_dummies(data.index.day_of_week, prefix="day", drop_first=True, dtype=float)
    month.index = weekday.index = data.index
    x = sm.add_constant(pd.concat([regressors, month, weekday], axis=1))
    # Prices on nearby days are related, which ordinary standard errors would ignore.
    fit = sm.OLS(data["price_eur_mwh"], x).fit(cov_type="HAC", cov_kwds={"maxlags": 14})
    low, high = fit.conf_int().loc["nuclear_mw"]
    return NuclearEffect(
        estimate=-fit.params["nuclear_mw"], low=-high, high=-low, days=int(fit.nobs)
    )
