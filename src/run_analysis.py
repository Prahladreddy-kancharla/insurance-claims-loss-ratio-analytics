"""Build the DuckDB model and run every analysis query in sql/.

Saves each result to reports/results/<query>.csv and prints a short summary.

    python src/run_analysis.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"


def split_sql(text: str) -> list[str]:
    """Drop full-line comments, then split on semicolons."""
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    return [s.strip() for s in code.split(";") if s.strip()]


def connect(project_root: Path = ROOT, db_path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    """Open DuckDB with relative paths (data/raw/...) resolved from project_root."""
    con = duckdb.connect(db_path)
    con.execute(f"set file_search_path = '{project_root}'")
    return con


def build_model(con: duckdb.DuckDBPyConnection) -> None:
    for statement in split_sql((SQL_DIR / "00_build_model.sql").read_text()):
        con.execute(statement)


def run_query(con: duckdb.DuckDBPyConnection, path: Path) -> pd.DataFrame:
    statements = split_sql(path.read_text())
    for s in statements[:-1]:  # setup statements, e.g. temp views
        con.execute(s)
    return con.execute(statements[-1]).df()


def run(project_root: Path = ROOT) -> dict[str, pd.DataFrame]:
    out_dir = project_root / "reports" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    con = connect(project_root, str(project_root / "data" / "claims.duckdb"))
    build_model(con)
    print("built model from 00_build_model.sql")

    results = {}
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        if path.name.startswith("00_"):
            continue
        df = run_query(con, path)
        df.to_csv(out_dir / f"{path.stem}.csv", index=False)
        results[path.stem] = df
        print(f"{path.stem}: {len(df)} rows")
    con.close()
    return results


if __name__ == "__main__":
    run()
