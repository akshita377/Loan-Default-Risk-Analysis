"""Live REST API backend + static web server for Loan Default Risk Analysis.

Runs on localhost (`http://127.0.0.1:8000`) and cloud hosts such as Railway
(`0.0.0.0:$PORT`). Automatically initializes SQLite from full Star Schema CSVs
when present locally or from `Dataset/sample_loans.csv` on cloud deployments,
and supports live CSV uploads (`POST /api/upload`) with instant recalculation.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Any

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

import pandas as pd
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
import uvicorn

from backend.db_builder import (
    DB_PATH,
    PROJECT_ROOT,
    SAMPLE_CSV,
    STAR_DIR,
    build_sqlite_database,
    load_raw_csv_into_sqlite,
)


_OVERVIEW_CACHE: dict[str, Any] = {}


def _ensure_db_ready() -> None:
    if not DB_PATH.exists():
        build_sqlite_database(STAR_DIR, DB_PATH)


def _get_conn(readonly: bool = True) -> sqlite3.Connection:
    _ensure_db_ready()
    if readonly:
        uri = DB_PATH.as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    else:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _read_meta(conn: sqlite3.Connection) -> dict[str, Any]:
    try:
        rows = conn.execute("SELECT key, value FROM APP_META").fetchall()
        out: dict[str, Any] = {}
        for r in rows:
            val = r["value"]
            try:
                out[r["key"]] = json.loads(val)
            except Exception:
                out[r["key"]] = val
        return out
    except sqlite3.OperationalError:
        total = int(conn.execute("SELECT COUNT(*) FROM FACT_LOANS").fetchone()[0])
        return {
            "source_name": "Full LendingClub 2007-2018 Q4 (Star Schema)",
            "raw_rows": total,
            "cleaned_rows": total,
            "audit_steps": [],
            "missing_summary": [],
        }


def _build_where(params: dict[str, str]) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    args: list[Any] = []

    grade = params.get("grade", "").strip()
    if grade and grade.lower() != "all":
        clauses.append("g.grade = ?")
        args.append(grade.upper())

    purpose = params.get("purpose", "").strip()
    if purpose and purpose.lower() != "all":
        clauses.append("p.purpose = ?")
        args.append(purpose.lower())

    term = params.get("term", "").strip()
    if term and term.lower() != "all":
        clauses.append("f.term_months = ?")
        args.append(int(term))

    year = params.get("year", "").strip()
    if year and year.lower() != "all":
        clauses.append("d.issue_year = ?")
        args.append(int(year))

    risk = params.get("risk_category", "").strip()
    if risk and risk.lower() != "all":
        clauses.append("f.risk_category = ?")
        args.append(risk)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, args


async def api_health(_request: Request) -> JSONResponse:
    conn = _get_conn()
    try:
        total = int(conn.execute("SELECT COUNT(*) FROM FACT_LOANS").fetchone()[0])
        meta = _read_meta(conn)
    finally:
        conn.close()
    return JSONResponse({
        "status": "ok",
        "engine": "SQLite (Star Schema)",
        "db_exists": True,
        "total_loans": total,
        "source_name": meta.get("source_name", "LendingClub Warehouse"),
    })


async def api_meta(_request: Request) -> JSONResponse:
    conn = _get_conn()
    try:
        meta = _read_meta(conn)
    finally:
        conn.close()
    return JSONResponse(meta)


async def api_filters(_request: Request) -> JSONResponse:
    conn = _get_conn()
    try:
        grades = [r[0] for r in conn.execute("SELECT DISTINCT grade FROM DIM_GRADE ORDER BY grade_order").fetchall()]
        purposes = [r[0] for r in conn.execute("SELECT DISTINCT purpose FROM DIM_PURPOSE ORDER BY purpose").fetchall()]
        years = [r[0] for r in conn.execute("SELECT DISTINCT issue_year FROM DIM_DATE ORDER BY issue_year").fetchall()]
        terms = [r[0] for r in conn.execute("SELECT DISTINCT term_months FROM FACT_LOANS WHERE term_months IS NOT NULL ORDER BY term_months").fetchall()]
        risks = ["Low Risk", "Medium Risk", "High Risk"]
    finally:
        conn.close()
    return JSONResponse({
        "grades": grades,
        "purposes": purposes,
        "years": years,
        "terms": terms,
        "risk_categories": risks,
    })


async def api_overview(request: Request) -> JSONResponse:
    params = dict(request.query_params)
    cache_key = "|".join(f"{k}={params.get(k, '')}" for k in ("grade", "purpose", "term", "year", "risk_category"))
    if cache_key in _OVERVIEW_CACHE:
        return JSONResponse(_OVERVIEW_CACHE[cache_key])

    t0 = time.perf_counter()
    where_sql, args = _build_where(params)
    base_from = f"""
        FROM FACT_LOANS f
        JOIN DIM_GRADE g ON f.grade_key = g.grade_key
        JOIN DIM_PURPOSE p ON f.purpose_key = p.purpose_key
        JOIN DIM_DATE d ON f.issue_date_key = d.date_key
        {where_sql}
    """

    conn = _get_conn()
    try:
        meta = _read_meta(conn)
        kpi_row = conn.execute(
            f"""
            SELECT
                COUNT(*) AS total_loans,
                COALESCE(SUM(f.loan_amount), 0) AS total_loan_amount,
                SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
                SUM(CASE WHEN f.default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
                SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
                SUM(CASE WHEN f.default_flag IS NULL THEN 1 ELSE 0 END) AS unresolved_loans,
                COALESCE(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 0) AS defaulted_loan_amount,
                COALESCE(AVG(f.loan_amount), 0) AS avg_loan_amount,
                COALESCE(AVG(f.interest_rate), 0) AS avg_int_rate_pct,
                COALESCE(SUM(f.interest_rate * f.loan_amount) / NULLIF(SUM(f.loan_amount), 0), 0) AS weighted_avg_int_rate_pct,
                COALESCE(AVG(CASE WHEN f.annual_income > 0 THEN f.annual_income END), 0) AS avg_annual_income,
                COALESCE(AVG(CASE WHEN f.dti >= 0 THEN f.dti END), 0) AS avg_dti_pct
            {base_from}
            """,
            args,
        ).fetchone()

        matured = int(kpi_row["matured_loans"] or 0)
        defaulted = int(kpi_row["defaulted_loans"] or 0)
        paid = int(kpi_row["fully_paid_loans"] or 0)
        default_rate = round((defaulted / matured) * 100.0, 4) if matured > 0 else 0.0
        paid_rate = round((paid / matured) * 100.0, 4) if matured > 0 else 0.0

        def _query_group(select_expr: str, group_expr: str, order_expr: str) -> list[dict[str, Any]]:
            rows = conn.execute(
                f"""
                SELECT
                    {select_expr} AS label,
                    COUNT(*) AS total_loans,
                    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
                    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
                    ROUND(
                        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
                        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
                        2
                    ) AS default_rate_pct,
                    ROUND(COALESCE(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 0), 2) AS defaulted_loan_amount,
                    ROUND(COALESCE(AVG(f.interest_rate), 0), 2) AS avg_int_rate_pct
                {base_from}
                GROUP BY {group_expr}
                ORDER BY {order_expr}
                """,
                args,
            ).fetchall()
            return [dict(r) for r in rows]

        by_grade = _query_group("g.grade", "g.grade, g.grade_order", "g.grade_order")
        by_income = _query_group(
            "f.income_category",
            "f.income_category",
            "CASE f.income_category WHEN '< $40K' THEN 1 WHEN '$40K - $69.9K' THEN 2 WHEN '$70K - $99.9K' THEN 3 WHEN '$100K - $149.9K' THEN 4 WHEN '$150K+' THEN 5 ELSE 6 END",
        )
        by_dti = _query_group(
            "f.dti_category",
            "f.dti_category",
            "CASE f.dti_category WHEN 'Low (< 10%)' THEN 1 WHEN 'Moderate (10% - 19.99%)' THEN 2 WHEN 'High (20% - 29.99%)' THEN 3 WHEN 'Very High (30%+)' THEN 4 ELSE 5 END",
        )
        by_purpose = _query_group("p.purpose", "p.purpose", "default_rate_pct DESC NULLS LAST")
        by_risk = _query_group(
            "f.risk_category",
            "f.risk_category",
            "CASE f.risk_category WHEN 'Low Risk' THEN 1 WHEN 'Medium Risk' THEN 2 WHEN 'High Risk' THEN 3 ELSE 4 END",
        )
        by_term = _query_group("CAST(f.term_months AS TEXT) || ' Months'", "f.term_months", "f.term_months")
        by_year = _query_group("CAST(d.issue_year AS TEXT)", "d.issue_year", "d.issue_year")
    finally:
        conn.close()

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    payload = {
        "query_ms": elapsed_ms,
        "source_name": meta.get("source_name", "LendingClub Warehouse"),
        "kpis": {
            "total_loans": int(kpi_row["total_loans"] or 0),
            "total_loan_amount": round(float(kpi_row["total_loan_amount"] or 0), 2),
            "defaulted_loans": defaulted,
            "fully_paid_loans": paid,
            "matured_loans": matured,
            "unresolved_loans": int(kpi_row["unresolved_loans"] or 0),
            "default_rate_pct": default_rate,
            "fully_paid_rate_pct": paid_rate,
            "defaulted_loan_amount": round(float(kpi_row["defaulted_loan_amount"] or 0), 2),
            "avg_loan_amount": round(float(kpi_row["avg_loan_amount"] or 0), 2),
            "avg_int_rate_pct": round(float(kpi_row["avg_int_rate_pct"] or 0), 2),
            "weighted_avg_int_rate_pct": round(float(kpi_row["weighted_avg_int_rate_pct"] or 0), 2),
            "avg_annual_income": round(float(kpi_row["avg_annual_income"] or 0), 2),
            "avg_dti_pct": round(float(kpi_row["avg_dti_pct"] or 0), 2),
        },
        "breakdowns": {
            "by_grade": by_grade,
            "by_income": by_income,
            "by_dti": by_dti,
            "by_purpose": by_purpose,
            "by_risk": by_risk,
            "by_term": by_term,
            "by_year": by_year,
        },
    }
    if len(_OVERVIEW_CACHE) < 64:
        _OVERVIEW_CACHE[cache_key] = payload
    return JSONResponse(payload)


async def api_loans(request: Request) -> JSONResponse:
    params = dict(request.query_params)
    limit = min(max(int(params.get("limit", 25)), 1), 200)
    offset = max(int(params.get("offset", 0)), 0)
    where_sql, args = _build_where(params)

    search = params.get("search", "").strip()
    if search:
        like = f"%{search}%"
        search_clause = "(f.loan_id LIKE ? OR p.purpose LIKE ? OR g.sub_grade LIKE ? OR f.addr_state LIKE ? OR s.loan_status LIKE ?)"
        where_sql = (where_sql + " AND " + search_clause) if where_sql else ("WHERE " + search_clause)
        args.extend([like, like, like, like, like])

    t0 = time.perf_counter()
    conn = _get_conn()
    try:
        rows = conn.execute(
            f"""
            SELECT
                f.loan_id,
                d.year_month AS issue_month,
                g.grade,
                g.sub_grade,
                p.purpose,
                f.term_months,
                f.loan_amount,
                f.interest_rate,
                f.annual_income,
                f.dti,
                h.home_ownership,
                f.addr_state,
                s.loan_status,
                s.status_category,
                f.risk_category
            FROM FACT_LOANS f
            JOIN DIM_DATE d ON f.issue_date_key = d.date_key
            JOIN DIM_GRADE g ON f.grade_key = g.grade_key
            JOIN DIM_PURPOSE p ON f.purpose_key = p.purpose_key
            JOIN DIM_LOAN_STATUS s ON f.loan_status_key = s.loan_status_key
            JOIN DIM_HOME_OWNERSHIP h ON f.home_ownership_key = h.home_ownership_key
            {where_sql}
            LIMIT ? OFFSET ?
            """,
            [*args, limit, offset],
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse({
        "query_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "limit": limit,
        "offset": offset,
        "rows": [dict(r) for r in rows],
    })


async def api_sql(request: Request) -> JSONResponse:
    body = await request.json()
    sql = str(body.get("sql", "")).strip().rstrip(";")
    if not sql:
        return JSONResponse({"error": "SQL query is empty."}, status_code=400)
    if not re.match(r"^(SELECT|WITH)\b", sql, flags=re.IGNORECASE):
        return JSONResponse({"error": "Only read-only SELECT / WITH queries are allowed."}, status_code=400)
    if re.search(r";\s*\S", sql):
        return JSONResponse({"error": "Only a single SQL statement is permitted."}, status_code=400)
    if re.search(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|ATTACH|PRAGMA|REPLACE)\b", sql, flags=re.IGNORECASE):
        return JSONResponse({"error": "Mutating or PRAGMA statements are blocked."}, status_code=400)

    t0 = time.perf_counter()
    conn = _get_conn()
    try:
        cur = conn.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = [dict(zip(cols, r)) for r in cur.fetchmany(250)]
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    finally:
        conn.close()

    return JSONResponse({
        "query_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "columns": cols,
        "rows": rows,
        "truncated_to_250": len(rows) == 250,
    })


async def api_estimate(request: Request) -> JSONResponse:
    body = await request.json()
    grade = str(body.get("grade", "C")).upper()
    term = int(body.get("term_months", 36))
    income_cat = str(body.get("income_category", "$40K - $69.9K"))
    dti_cat = str(body.get("dti_category", "Moderate (10% - 19.99%)"))

    conn = _get_conn()
    try:
        levels = [
            ("Exact Cohort (Grade x Term x Income x DTI)", "g.grade = ? AND f.term_months = ? AND f.income_category = ? AND f.dti_category = ?", [grade, term, income_cat, dti_cat]),
            ("Broad Cohort (Grade x Term x Income)", "g.grade = ? AND f.term_months = ? AND f.income_category = ?", [grade, term, income_cat]),
            ("Grade x Term Cohort", "g.grade = ? AND f.term_months = ?", [grade, term]),
            ("Grade Cohort", "g.grade = ?", [grade]),
        ]
        chosen = None
        chosen_desc = ""
        for desc, where_expr, args in levels:
            row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS total_loans,
                    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
                    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
                    ROUND(AVG(f.interest_rate), 2) AS avg_int_rate_pct,
                    ROUND(AVG(f.loan_amount), 2) AS avg_loan_amount
                FROM FACT_LOANS f
                JOIN DIM_GRADE g ON f.grade_key = g.grade_key
                WHERE {where_expr}
                """,
                args,
            ).fetchone()
            if row and int(row["matured_loans"] or 0) >= 10:
                chosen = row
                chosen_desc = desc
                break
    finally:
        conn.close()

    if chosen is None:
        return JSONResponse({"error": "Insufficient matured records for this cohort."}, status_code=404)

    matured = int(chosen["matured_loans"])
    defaulted = int(chosen["defaulted_loans"])
    rate_pct = round((defaulted / matured) * 100.0, 2)
    tier = "Low Risk" if rate_pct < 12.0 else ("Medium Risk" if rate_pct < 22.0 else "High Risk")

    return JSONResponse({
        "cohort_level": chosen_desc,
        "total_loans": int(chosen["total_loans"]),
        "matured_loans": matured,
        "defaulted_loans": defaulted,
        "observed_default_rate_pct": rate_pct,
        "avg_int_rate_pct": float(chosen["avg_int_rate_pct"] or 0),
        "avg_loan_amount": float(chosen["avg_loan_amount"] or 0),
        "indicative_risk_tier": tier,
        "disclaimer": "Historical empirical cohort rate for educational demonstration only — not an underwriting decision.",
    })


async def api_upload(request: Request) -> JSONResponse:
    """Accept a CSV upload, clean & engineer features via loan_analytics, and reload SQLite."""
    form = await request.form()
    upload = form.get("file")
    if upload is None:
        return JSONResponse({"error": "No CSV file provided under form field `file`."}, status_code=400)

    filename = getattr(upload, "filename", "uploaded.csv") or "uploaded.csv"
    if not filename.lower().endswith(".csv"):
        return JSONResponse({"error": "Only .csv files are supported."}, status_code=400)

    raw_bytes = await upload.read()
    if len(raw_bytes) == 0:
        return JSONResponse({"error": "Uploaded CSV file is empty."}, status_code=400)
    if len(raw_bytes) > 100 * 1024 * 1024:
        return JSONResponse({"error": "CSV file exceeds 100 MB web upload limit."}, status_code=413)

    try:
        raw_df = pd.read_csv(io.BytesIO(raw_bytes), low_memory=False)
        summary = load_raw_csv_into_sqlite(raw_df, source_name=filename, db_path=DB_PATH)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    _OVERVIEW_CACHE.clear()
    return JSONResponse({"status": "ok", **summary})


async def api_reset(_request: Request) -> JSONResponse:
    """Reset active database back to the default LendingClub dataset."""
    _OVERVIEW_CACHE.clear()
    if (STAR_DIR / "FACT_LOANS.csv").exists():
        build_sqlite_database(STAR_DIR, DB_PATH)
        source = "Full LendingClub 2007-2018 Q4 (Star Schema)"
    elif SAMPLE_CSV.exists():
        sample_df = pd.read_csv(SAMPLE_CSV, low_memory=False)
        load_raw_csv_into_sqlite(sample_df, source_name="LendingClub Real Sample (5,000 Loans)", db_path=DB_PATH)
        source = "LendingClub Real Sample (5,000 Loans)"
    else:
        return JSONResponse({"error": "No default dataset available to restore."}, status_code=404)
    return JSONResponse({"status": "ok", "source_name": source})


async def api_download_cleaned(_request: Request) -> Response:
    """Download up to 50,000 cleaned rows from the active SQLite warehouse as CSV."""
    conn = _get_conn()
    try:
        df = pd.read_sql_query(
            """
            SELECT
                f.loan_id, d.full_date AS issue_d, g.grade, g.sub_grade, p.purpose,
                f.term_months, f.loan_amount, f.interest_rate, f.annual_income, f.dti,
                h.home_ownership, f.addr_state, s.loan_status, s.status_category,
                f.income_category, f.dti_category, f.risk_category, f.default_flag
            FROM FACT_LOANS f
            JOIN DIM_DATE d ON f.issue_date_key = d.date_key
            JOIN DIM_GRADE g ON f.grade_key = g.grade_key
            JOIN DIM_PURPOSE p ON f.purpose_key = p.purpose_key
            JOIN DIM_LOAN_STATUS s ON f.loan_status_key = s.loan_status_key
            JOIN DIM_HOME_OWNERSHIP h ON f.home_ownership_key = h.home_ownership_key
            LIMIT 50000
            """,
            conn,
        )
    finally:
        conn.close()
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="loanrisk_cleaned_export.csv"'},
    )


routes = [
    Route("/api/health", api_health, methods=["GET"]),
    Route("/api/meta", api_meta, methods=["GET"]),
    Route("/api/filters", api_filters, methods=["GET"]),
    Route("/api/overview", api_overview, methods=["GET"]),
    Route("/api/loans", api_loans, methods=["GET"]),
    Route("/api/sql", api_sql, methods=["POST"]),
    Route("/api/estimate", api_estimate, methods=["POST"]),
    Route("/api/upload", api_upload, methods=["POST"]),
    Route("/api/reset", api_reset, methods=["POST"]),
    Route("/api/download/cleaned", api_download_cleaned, methods=["GET"]),
    Mount("/", app=StaticFiles(directory=str(PROJECT_ROOT), html=True), name="static"),
]

app = Starlette(debug=False, routes=routes)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


if __name__ == "__main__":
    _ensure_db_ready()
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    uvicorn.run(app, host=host, port=port, log_level="info")
