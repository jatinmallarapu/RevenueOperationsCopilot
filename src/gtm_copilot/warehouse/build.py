"""Load labeled source files, run actual dbt models, then expose read-only snapshots to the UI."""

import json
import os
import subprocess
from pathlib import Path

import duckdb

from gtm_copilot.config import ROOT

PROJECT = Path(__file__).parent / "dbt_project"


def build(runtime):
    path = (runtime / "customer360.duckdb").resolve()
    with duckdb.connect(str(path)) as c:
        for table, file in (
            ("raw_accounts", "accounts.csv"),
            ("raw_usage", "usage.csv"),
            ("raw_billing", "billing.csv"),
        ):
            source = str(ROOT / "data" / "demo" / file).replace("'", "''")
            c.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv_auto('{source}')")
    env = {
        **os.environ,
        "PARCEL_WAREHOUSE": str(path),
        # A wheel's installed project is read-only to the non-root container user.
        "DBT_TARGET_PATH": str((runtime / "dbt-target").resolve()),
        "DBT_LOG_PATH": str((runtime / "dbt-logs").resolve()),
    }
    for command in ("run", "test"):
        subprocess.run(
            ["dbt", command, "--project-dir", str(PROJECT), "--profiles-dir", str(PROJECT)],
            env=env,
            check=True,
        )
    rows = health(runtime)
    (runtime / "health.json").write_text(json.dumps(rows, default=str, indent=2), encoding="utf-8")
    return rows


def health(runtime):
    path = runtime / "customer360.duckdb"
    if not path.exists():
        return []
    with duckdb.connect(str(path), read_only=True) as c:
        cursor = c.execute("SELECT * FROM account_health ORDER BY name")
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
