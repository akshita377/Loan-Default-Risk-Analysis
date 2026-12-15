"""Build and update the indexed SQLite Star Schema warehouse (`data/loan_risk.db`).

Supports:
  1. Loading pre-generated Star Schema CSVs from `Dataset/star_schema/*.csv`
     (local 2,260,668-row full LendingClub dataset).
  2. Loading any cleaned DataFrame (uploaded CSV or `Dataset/sample_loans.csv`
     on cloud/Railway deployments) via `load_cleaned_df_into_sqlite()`.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PYTHON_DIR = PROJECT_ROOT / "Python"
STAR_DIR = PROJECT_ROOT / "Dataset" / "star_schema"
SAMPLE_CSV = PROJECT_ROOT / "Dataset" / "sample_loans.csv"
DB_PATH = PROJECT_ROOT / "data" / "loan_risk.db"

if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from loan_analytics import (  # noqa: E402
    assign_risk_categories,
    clean_loans_dataframe,
    engineer_features,
    export_star_schema,
    parse_percentage_series,
)


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = OFF;
PRAGMA temp_store = MEMORY;

DROP TABLE IF EXISTS FACT_LOANS;
DROP TABLE IF EXISTS DIM_DATE;
DROP TABLE IF EXISTS DIM_GRADE;
DROP TABLE IF EXISTS DIM_PURPOSE;
DROP TABLE IF EXISTS DIM_EMPLOYMENT;
DROP TABLE IF EXISTS DIM_LOAN_STATUS;
DROP TABLE IF EXISTS DIM_HOME_OWNERSHIP;
DROP TABLE IF EXISTS APP_META;

CREATE TABLE APP_META (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);

CREATE TABLE DIM_DATE (
    date_key       INTEGER PRIMARY KEY,
    full_date      TEXT NOT NULL,
    issue_year     INTEGER NOT NULL,
    issue_quarter  INTEGER NOT NULL,
    quarter_label  TEXT NOT NULL,
    issue_month    INTEGER NOT NULL,
    month_name     TEXT NOT NULL,
    year_month     TEXT NOT NULL
);

CREATE TABLE DIM_GRADE (
    grade_key        INTEGER PRIMARY KEY,
    grade            TEXT NOT NULL,
    sub_grade        TEXT NOT NULL,
    grade_order      INTEGER NOT NULL,
    sub_grade_order  INTEGER NOT NULL
);

CREATE TABLE DIM_PURPOSE (
    purpose_key    INTEGER PRIMARY KEY,
    purpose        TEXT NOT NULL,
    purpose_group  TEXT NOT NULL
);

CREATE TABLE DIM_EMPLOYMENT (
    employment_key       INTEGER PRIMARY KEY,
    employment_length    TEXT NOT NULL,
    emp_length_years     REAL,
    emp_length_category  TEXT NOT NULL
);

CREATE TABLE DIM_LOAN_STATUS (
    loan_status_key  INTEGER PRIMARY KEY,
    loan_status      TEXT NOT NULL,
    default_flag     INTEGER,
    status_category  TEXT NOT NULL,
    is_matured_flag  INTEGER NOT NULL
);

CREATE TABLE DIM_HOME_OWNERSHIP (
    home_ownership_key  INTEGER PRIMARY KEY,
    home_ownership      TEXT NOT NULL
);

CREATE TABLE FACT_LOANS (
    loan_id                 TEXT PRIMARY KEY,
    issue_date_key          INTEGER NOT NULL,
    grade_key               INTEGER NOT NULL,
    purpose_key             INTEGER NOT NULL,
    employment_key          INTEGER NOT NULL,
    loan_status_key         INTEGER NOT NULL,
    home_ownership_key      INTEGER NOT NULL,
    loan_amount             REAL NOT NULL,
    funded_amount           REAL,
    interest_rate           REAL NOT NULL,
    installment             REAL,
    term_months             INTEGER,
    annual_income           REAL,
    dti                     REAL,
    verification_status     TEXT,
    addr_state              TEXT,
    fico_avg                REAL,
    income_category         TEXT NOT NULL,
    loan_amount_category    TEXT NOT NULL,
    interest_rate_category  TEXT NOT NULL,
    dti_category            TEXT NOT NULL,
    loan_age_months         REAL,
    risk_category           TEXT NOT NULL,
    default_flag            INTEGER
);
"""

INDEX_SQL = """
CREATE INDEX idx_fact_date ON FACT_LOANS (issue_date_key);
CREATE INDEX idx_fact_grade ON FACT_LOANS (grade_key);
CREATE INDEX idx_fact_purpose ON FACT_LOANS (purpose_key);
CREATE INDEX idx_fact_status ON FACT_LOANS (loan_status_key);
CREATE INDEX idx_fact_term ON FACT_LOANS (term_months);
CREATE INDEX idx_fact_risk ON FACT_LOANS (risk_category);
CREATE INDEX idx_fact_income_cat ON FACT_LOANS (income_category);
CREATE INDEX idx_fact_dti_cat ON FACT_LOANS (dti_category);
CREATE INDEX idx_fact_default ON FACT_LOANS (default_flag);
"""

COLUMN_ALIASES: dict[str, list[str]] = {
    "id": ["id", "loan_id", "listing_id"],
    "loan_amnt": ["loan_amnt", "loan_amount", "amount", "principal", "funded_amnt"],
    "funded_amnt": ["funded_amnt", "funded_amount"],
    "annual_inc": ["annual_inc", "annual_income", "income", "borrower_income"],
    "grade": ["grade", "loan_grade", "credit_grade"],
    "sub_grade": ["sub_grade", "subgrade", "loan_sub_grade"],
    "int_rate": ["int_rate", "interest_rate", "rate", "apr"],
    "loan_status": ["loan_status", "status", "loan_outcome"],
    "purpose": ["purpose", "loan_purpose", "category"],
    "term": ["term", "loan_term", "term_months", "duration"],
    "dti": ["dti", "debt_to_income", "dti_ratio"],
    "issue_d": ["issue_d", "issue_date", "origination_date", "funded_date"],
    "emp_length": ["emp_length", "employment_length", "emp_tenure"],
    "home_ownership": ["home_ownership", "housing_status", "home_status"],
    "verification_status": ["verification_status", "income_verified"],
    "addr_state": ["addr_state", "state"],
    "fico_range_low": ["fico_range_low", "fico_low"],
    "fico_range_high": ["fico_range_high", "fico_high"],
    "installment": ["installment", "monthly_payment"],
}


def _coerce(val: str, kind: str):
    if val == "" or val is None:
        return None
    if kind == "int":
        return int(float(val))
    if kind == "float":
        return float(val)
    return val


def _load_csv_into_table(conn: sqlite3.Connection, csv_path: Path, table: str, col_types: list[tuple[str, str]]) -> int:
    cols = [c for c, _ in col_types]
    placeholders = ",".join(["?"] * len(cols))
    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})"
    total = 0
    batch: list[tuple] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            batch.append(tuple(_coerce(row.get(c, ""), k) for c, k in col_types))
            if len(batch) >= 25000:
                conn.executemany(sql, batch)
                total += len(batch)
                batch.clear()
        if batch:
            conn.executemany(sql, batch)
            total += len(batch)
    return total


def _write_star_csvs_to_sqlite(star_dir: Path, db_path: Path, meta: dict[str, Any] | None = None) -> Path:
    t0 = time.perf_counter()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_SQL)
        conn.execute("BEGIN")

        dims = [
            ("DIM_DATE", "DIM_DATE.csv", [
                ("date_key", "int"), ("full_date", "str"), ("issue_year", "int"),
                ("issue_quarter", "int"), ("quarter_label", "str"), ("issue_month", "int"),
                ("month_name", "str"), ("year_month", "str"),
            ]),
            ("DIM_GRADE", "DIM_GRADE.csv", [
                ("grade_key", "int"), ("grade", "str"), ("sub_grade", "str"),
                ("grade_order", "int"), ("sub_grade_order", "int"),
            ]),
            ("DIM_PURPOSE", "DIM_PURPOSE.csv", [
                ("purpose_key", "int"), ("purpose", "str"), ("purpose_group", "str"),
            ]),
            ("DIM_EMPLOYMENT", "DIM_EMPLOYMENT.csv", [
                ("employment_key", "int"), ("employment_length", "str"),
                ("emp_length_years", "float"), ("emp_length_category", "str"),
            ]),
            ("DIM_LOAN_STATUS", "DIM_LOAN_STATUS.csv", [
                ("loan_status_key", "int"), ("loan_status", "str"),
                ("default_flag", "int"), ("status_category", "str"), ("is_matured_flag", "int"),
            ]),
            ("DIM_HOME_OWNERSHIP", "DIM_HOME_OWNERSHIP.csv", [
                ("home_ownership_key", "int"), ("home_ownership", "str"),
            ]),
        ]
        for tbl, fname, spec in dims:
            _load_csv_into_table(conn, star_dir / fname, tbl, spec)

        fact_spec = [
            ("loan_id", "str"), ("issue_date_key", "int"), ("grade_key", "int"),
            ("purpose_key", "int"), ("employment_key", "int"), ("loan_status_key", "int"),
            ("home_ownership_key", "int"), ("loan_amount", "float"), ("funded_amount", "float"),
            ("interest_rate", "float"), ("installment", "float"), ("term_months", "int"),
            ("annual_income", "float"), ("dti", "float"), ("verification_status", "str"),
            ("addr_state", "str"), ("fico_avg", "float"), ("income_category", "str"),
            ("loan_amount_category", "str"), ("interest_rate_category", "str"),
            ("dti_category", "str"), ("loan_age_months", "float"),
            ("risk_category", "str"), ("default_flag", "int"),
        ]
        fact_cnt = _load_csv_into_table(conn, star_dir / "FACT_LOANS.csv", "FACT_LOANS", fact_spec)

        meta_payload = meta or {
            "source_name": "Full LendingClub 2007-2018 Q4 (Oracle/Star Schema)",
            "raw_rows": fact_cnt,
            "cleaned_rows": fact_cnt,
            "audit_steps": [],
            "missing_summary": [],
        }
        for k, v in meta_payload.items():
            conn.execute(
                "INSERT OR REPLACE INTO APP_META (key, value) VALUES (?, ?)",
                (k, v if isinstance(v, str) else json.dumps(v)),
            )
        conn.commit()
        conn.executescript(INDEX_SQL)
        conn.commit()
    finally:
        conn.close()

    elapsed = time.perf_counter() - t0
    print(f"Built {db_path} ({db_path.stat().st_size / (1024*1024):.1f} MB) in {elapsed:.1f}s")
    return db_path


def normalize_and_clean_raw_df(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]], list[dict[str, Any]]]:
    """Map flexible column headers, inspect missingness, clean, engineer features, and classify risk."""
    lower_to_actual = {c.strip().lower(): c for c in raw_df.columns}
    rename_map: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in raw_df.columns:
            continue
        for alias in aliases:
            if alias.lower() in lower_to_actual:
                rename_map[lower_to_actual[alias.lower()]] = canonical
                break

    work = raw_df.rename(columns=rename_map).copy()
    if "id" not in work.columns:
        work["id"] = [str(i) for i in range(1, len(work) + 1)]
    if "grade" not in work.columns:
        work["grade"] = "C"
    if "sub_grade" not in work.columns:
        work["sub_grade"] = work["grade"].astype(str).str.upper() + "1"
    if "purpose" not in work.columns:
        work["purpose"] = "other"
    if "home_ownership" not in work.columns:
        work["home_ownership"] = "OTHER"
    if "emp_length" not in work.columns:
        work["emp_length"] = "Unknown"
    if "issue_d" not in work.columns:
        work["issue_d"] = "Jan-2018"
    if "loan_status" not in work.columns:
        raise ValueError("Uploaded CSV must contain a `loan_status` (or `status`) column.")
    if "loan_amnt" not in work.columns:
        raise ValueError("Uploaded CSV must contain a `loan_amnt` (or `loan_amount`) column.")
    if "int_rate" not in work.columns:
        work["int_rate"] = 12.0
    else:
        work["int_rate"] = parse_percentage_series(work["int_rate"]).fillna(12.0)

    missing_summary = [
        {
            "column": str(col),
            "missing_count": int(work[col].isna().sum()),
            "missing_pct": round(float(work[col].isna().mean() * 100.0), 2),
        }
        for col in work.columns
    ]
    missing_summary.sort(key=lambda r: r["missing_pct"], reverse=True)

    clean_df, audit_steps = clean_loans_dataframe(work)
    if clean_df.empty:
        raise ValueError("No valid loan records remained after cleaning (check loan_amnt > 0, int_rate, and loan_status).")
    clean_df = engineer_features(clean_df)
    clean_df, _ = assign_risk_categories(clean_df)

    # Ensure optional columns exist for Star Schema export
    for opt_col, default_val in [
        ("funded_amnt", clean_df["loan_amnt"]),
        ("installment", 0.0),
        ("term_months", 36),
        ("annual_inc", None),
        ("dti", None),
        ("verification_status", "Not Verified"),
        ("addr_state", "UNK"),
        ("fico_avg", None),
    ]:
        if opt_col not in clean_df.columns:
            clean_df[opt_col] = default_val

    return clean_df, [s.to_dict() for s in audit_steps], missing_summary


def load_raw_csv_into_sqlite(
    raw_df: pd.DataFrame,
    source_name: str,
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    """Clean a raw DataFrame and load its Star Schema into SQLite."""
    clean_df, audit_steps, missing_summary = normalize_and_clean_raw_df(raw_df)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_star = Path(tmpdir)
        counts = export_star_schema(clean_df, tmp_star)
        meta = {
            "source_name": source_name,
            "raw_rows": int(len(raw_df)),
            "cleaned_rows": int(len(clean_df)),
            "audit_steps": audit_steps,
            "missing_summary": missing_summary[:20],
        }
        _write_star_csvs_to_sqlite(tmp_star, db_path, meta=meta)
    return {
        "source_name": source_name,
        "raw_rows": int(len(raw_df)),
        "cleaned_rows": int(len(clean_df)),
        "rows_removed": int(len(raw_df) - len(clean_df)),
        "audit_steps": audit_steps,
        "star_counts": counts,
    }


def build_sqlite_database(star_dir: Path = STAR_DIR, db_path: Path = DB_PATH) -> Path:
    """Build SQLite DB from pre-built Star Schema CSVs if present, else from Dataset/sample_loans.csv."""
    if (star_dir / "FACT_LOANS.csv").exists():
        return _write_star_csvs_to_sqlite(star_dir, db_path)
    if SAMPLE_CSV.exists():
        sample_df = pd.read_csv(SAMPLE_CSV, low_memory=False)
        load_raw_csv_into_sqlite(sample_df, source_name="LendingClub Real Sample (5,000 Loans)", db_path=db_path)
        return db_path
    raise FileNotFoundError(
        f"Neither {star_dir / 'FACT_LOANS.csv'} nor {SAMPLE_CSV} exists."
    )


if __name__ == "__main__":
    build_sqlite_database()
