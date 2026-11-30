"""Run the SQL pipeline: load the CSVs into DuckDB, then run sql/*.sql in order.

DuckDB is an in-process database: no server, it lives inside Python. All the
business logic is in the numbered .sql files, so you can read and change it
without touching this file.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
INPUT_TABLES = ["campaign_plan", "id_mapping", "ad_server", "dsp", "verification"]


def load_config(path: str | Path = ROOT / "config.toml") -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def run(input_dir: str | Path | None = None, config: dict | None = None,
        db_path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    """Run the whole pipeline and return the open connection.

    The caller can then query any table, e.g. `con.sql("FROM line_kpis").df()`.
    """
    config = config or load_config()
    input_dir = Path(input_dir or ROOT / config["data"]["input_dir"])
    con = duckdb.connect(db_path)

    # 1. Raw CSVs -> raw_* tables. all_varchar keeps them as text, so the
    #    type casting happens in one visible place: 01_stage.sql.
    for name in INPUT_TABLES:
        path = input_dir / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Missing input file: {path}")
        con.execute(
            f"CREATE OR REPLACE TABLE raw_{name} AS "
            "SELECT * FROM read_csv(?, header = true, all_varchar = true)",
            [str(path)],
        )

    # 2. Thresholds from config.toml -> a one-row settings table the SQL can join.
    t = config["thresholds"]
    con.execute(
        "CREATE OR REPLACE TABLE settings AS SELECT "
        "?::DOUBLE AS review_pct, ?::DOUBLE AS investigate_pct, "
        "?::DOUBLE AS underdelivery_pct, ?::DOUBLE AS ivt_max_pct",
        [t["review_pct"], t["investigate_pct"], t["underdelivery_pct"], t["ivt_max_pct"]],
    )

    # 3. The SQL steps, in file-name order.
    for sql_file in sorted(SQL_DIR.glob("*.sql")):
        con.execute(sql_file.read_text(encoding="utf-8"))

    return con
