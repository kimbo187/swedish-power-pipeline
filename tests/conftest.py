import numpy as np
import pandas as pd
import pytest


def api_payload(timestamps, values: dict, licence: str = "CC BY 4.0 (example)") -> dict:
    """An answer in the same format as the Energy-Charts API."""
    local = pd.DatetimeIndex(timestamps).tz_convert("Europe/Stockholm")
    return {
        "license": licence,
        "data": [
            {"timestamp": t.isoformat(), "values": {k: float(v[i]) for k, v in values.items()}}
            for i, t in enumerate(local)
        ],
    }


@pytest.fixture(scope="session")
def daily():
    """Made-up daily data where 1 GW less nuclear power raises the price by 10 EUR/MWh."""
    rng = np.random.default_rng(1)
    days = pd.date_range("2024-01-01", periods=900, name="date_local")
    nuclear = 5500 + rng.normal(0, 600, len(days))
    wind = 4000 + rng.normal(0, 1500, len(days))
    load = 15000 + 3000 * np.cos(2 * np.pi * days.day_of_year / 365) + rng.normal(0, 500, len(days))
    noise = pd.Series(rng.normal(0, 4, len(days))).ewm(span=5).mean().to_numpy()
    price = 120 - 0.010 * nuclear - 0.006 * wind + 0.001 * load + noise
    return pd.DataFrame(
        {
            "price_eur_mwh": price,
            "negative_price_hours": 0,
            "nuclear_mw": nuclear,
            "wind_mw": wind,
            "hydro_mw": 7000.0,
            "load_mw": load,
        },
        index=days,
    )
