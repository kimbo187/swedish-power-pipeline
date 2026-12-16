"""Command line entry point: ``power run`` does everything, or run one step at a time."""

import argparse
import logging
import os
import subprocess
from pathlib import Path

import duckdb

from power.ingest import download
from power.report import build_report


def show_failures(database: Path) -> None:
    """Print the rows that a data test rejected, so that the log shows what is wrong."""
    with duckdb.connect(str(database), read_only=True) as connection:
        tables = connection.sql(
            "select table_name from information_schema.tables "
            "where table_schema like '%dbt_test__audit'"
        ).fetchall()
        for (table,) in tables:
            rows = connection.sql(f'select * from main_dbt_test__audit."{table}" limit 20').df()
            if len(rows):
                logging.error("Data test %s failed for:\n%s", table, rows.to_string())


def transform(root: Path) -> None:
    """Build and test the dbt models."""
    raw = (root / "data" / "raw").resolve()
    database = (root / "data" / "power.duckdb").resolve()
    result = subprocess.run(
        ["dbt", "build", "--profiles-dir", ".", "--store-failures", "--vars", f"raw_path: {raw}"],
        cwd=root / "dbt",
        env={**os.environ, "POWER_DB": str(database), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
    )
    if result.returncode:
        show_failures(database)
        raise SystemExit("The data did not pass the tests, so nothing is published")


def main() -> None:
    parser = argparse.ArgumentParser(description="Swedish electricity price pipeline")
    parser.add_argument("step", choices=["run", "download", "transform", "report"])
    step = parser.parse_args().step
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    root = Path.cwd()
    if step in ("run", "download"):
        download(root / "data" / "raw")
    if step in ("run", "transform"):
        transform(root)
    if step in ("run", "report"):
        content = build_report(root / "data" / "power.duckdb", root / "site")
        for key in ("last_price_day", "forecast", "effect", "scores", "test_period", "drop_count"):
            logging.info("%s: %s", key, content[key])


if __name__ == "__main__":
    main()
