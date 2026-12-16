# Swedish Power Pipeline

[![Pipeline](https://github.com/kimbo187/swedish-power-pipeline/actions/workflows/pipeline.yml/badge.svg)](https://github.com/kimbo187/swedish-power-pipeline/actions/workflows/pipeline.yml)

A daily pipeline that downloads Swedish electricity prices and nuclear output, checks the data, predicts the next day's price and publishes the result.

**Live report: [kimbo187.github.io/swedish-power-pipeline](https://kimbo187.github.io/swedish-power-pipeline/)**

## Questions

1. How does the electricity price in southern Sweden move when nuclear output falls?
2. Can the price for tomorrow be predicted better than with a simple rule?

## How it works

```mermaid
flowchart LR
    API[Energy-Charts API] --> R[Parquet files<br/>one per year]
    R --> D[dbt and DuckDB<br/>hourly, daily and monthly tables]
    D --> T{Data tests}
    T -- pass --> M[Forecast and analysis]
    M --> P[Report on GitHub Pages]
    T -- fail --> X[Stop, keep the old report]
```

GitHub Actions runs everything each morning. A change to the code is tested and published in the same way.

## What it shows

- **Data engineering:** an incremental download that respects the rate limit of the API, SQL models in dbt and data tests that stop bad data from being published
- **Time handling:** hourly and 15-minute data, Swedish days with 23 or 25 hours, and no averages for incomplete days
- **Honest evaluation:** the forecast is tested on a full year without using information from the future, and is compared with simple rules
- **CI/CD:** linting, tests and publishing on every change

The method and its limitations are described in [docs/method.md](docs/method.md).

## Run it

You need Python 3.11 or later.

```bash
git clone https://github.com/kimbo187/swedish-power-pipeline.git
cd swedish-power-pipeline
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest       # run the tests
power run    # download the data and build the report in site/
```

The first download takes several minutes, because the API allows about two requests per minute.

## Project structure

```text
src/power/
  ingest.py     download from the API
  forecast.py   features, models and test on past data
  analysis.py   nuclear output and price
  report.py     build the page and the CSV file
dbt/            SQL models and data tests
tests/          tests for the code and the dbt models
docs/           method and limitations
```

## Data sources

Prices: Bundesnetzagentur | SMARD.de, CC BY 4.0. Production: [energy-charts.info](https://energy-charts.info), CC BY 4.0. The data is averaged per hour, day and week.

## Contact

Kamal Tikabo: [LinkedIn](https://www.linkedin.com/in/kamal-tikabo-2a9150182) | [GitHub](https://github.com/kimbo187)
