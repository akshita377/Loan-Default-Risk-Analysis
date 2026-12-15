"""Integration tests for backend/app.py and backend/db_builder.py (API, CSV upload, SQLite)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app import (  # noqa: E402
    DB_PATH,
    api_download_cleaned,
    api_estimate,
    api_filters,
    api_health,
    api_loans,
    api_meta,
    api_overview,
    api_sql,
)
from backend.db_builder import load_raw_csv_into_sqlite  # noqa: E402


class _DummyRequest:
    def __init__(self, query_params: dict[str, str] | None = None, body: dict | None = None) -> None:
        self.query_params = query_params or {}
        self._body = body or {}

    async def json(self) -> dict:
        return self._body


class TestBackendUploadAndCloudSample(unittest.TestCase):
    def test_sample_csv_loads_and_custom_csv_cleans_into_sqlite(self) -> None:
        sample_path = PROJECT_ROOT / "Dataset" / "sample_loans.csv"
        self.assertTrue(sample_path.exists(), "Dataset/sample_loans.csv should exist for Railway boot")
        sample_df = pd.read_csv(sample_path, low_memory=False)
        self.assertEqual(len(sample_df), 5000)

        custom_df = pd.DataFrame([
            {"loan_amount": 10000, "annual_income": 60000, "interest_rate": "11.5%", "status": "Fully Paid", "grade": "B", "purpose": "credit_card", "term": "36 months", "dti": 12.0},
            {"loan_amount": 20000, "annual_income": 35000, "interest_rate": "24.0%", "status": "Charged Off", "grade": "E", "purpose": "small_business", "term": "60 months", "dti": 28.0},
            {"loan_amount": 15000, "annual_income": 80000, "interest_rate": "14.0%", "status": "Current", "grade": "C", "purpose": "debt_consolidation", "term": "36 months", "dti": 16.0},
        ])
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_db = Path(tmpdir) / "upload_test.db"
            res = load_raw_csv_into_sqlite(custom_df, source_name="custom_upload.csv", db_path=tmp_db)
            self.assertEqual(res["cleaned_rows"], 3)
            self.assertTrue(tmp_db.exists())


@unittest.skipUnless(DB_PATH.exists(), "data/loan_risk.db not built")
class TestBackendAPI(unittest.TestCase):
    def test_health_filters_and_meta(self) -> None:
        resp = asyncio.run(api_health(_DummyRequest()))
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.body)
        self.assertEqual(data["status"], "ok")
        self.assertGreater(data["total_loans"], 0)

        m_resp = asyncio.run(api_meta(_DummyRequest()))
        self.assertEqual(m_resp.status_code, 200)

        f_resp = asyncio.run(api_filters(_DummyRequest()))
        f_data = json.loads(f_resp.body)
        self.assertIn("A", f_data["grades"])

    def test_overview_full_and_filtered(self) -> None:
        full_resp = asyncio.run(api_overview(_DummyRequest()))
        full_data = json.loads(full_resp.body)
        self.assertEqual(full_data["kpis"]["total_loans"], 2260668)
        self.assertAlmostEqual(full_data["kpis"]["default_rate_pct"], 19.9807, places=3)

        flt_resp = asyncio.run(api_overview(_DummyRequest({"grade": "A", "term": "36"})))
        flt_data = json.loads(flt_resp.body)
        self.assertGreater(flt_data["kpis"]["total_loans"], 0)
        self.assertLess(flt_data["kpis"]["total_loans"], 2260668)

    def test_loans_sql_estimate_and_download(self) -> None:
        l_resp = asyncio.run(api_loans(_DummyRequest({"grade": "C", "limit": "5"})))
        self.assertEqual(len(json.loads(l_resp.body)["rows"]), 5)

        bad_sql = asyncio.run(api_sql(_DummyRequest(body={"sql": "DROP TABLE FACT_LOANS;"})))
        self.assertEqual(bad_sql.status_code, 400)

        good_sql = asyncio.run(api_sql(_DummyRequest(body={"sql": "SELECT COUNT(*) AS cnt FROM DIM_GRADE"})))
        self.assertEqual(json.loads(good_sql.body)["rows"][0]["cnt"], 35)

        est_resp = asyncio.run(api_estimate(_DummyRequest(body={
            "grade": "C", "term_months": 36,
            "income_category": "$40K - $69.9K", "dti_category": "Moderate (10% - 19.99%)",
        })))
        self.assertEqual(est_resp.status_code, 200)
        self.assertGreater(json.loads(est_resp.body)["matured_loans"], 30)

        dl_resp = asyncio.run(api_download_cleaned(_DummyRequest()))
        self.assertEqual(dl_resp.status_code, 200)
        self.assertIn(b"loan_id,issue_d,grade", dl_resp.body[:150])


if __name__ == "__main__":
    unittest.main()
