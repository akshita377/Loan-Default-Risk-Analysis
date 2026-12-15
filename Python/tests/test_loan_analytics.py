"""Unit tests for Python/loan_analytics.py (cleaning, target mapping, KPIs, Star Schema)."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loan_analytics import (
    assign_risk_categories,
    clean_loans_dataframe,
    compute_portfolio_kpis,
    engineer_features,
    export_star_schema,
    map_loan_status_to_target,
)


class TestLoanAnalytics(unittest.TestCase):
    def _sample_raw_df(self) -> pd.DataFrame:
        return pd.DataFrame([
            {
                "id": "1001", "loan_amnt": 10000, "funded_amnt": 10000, "term": " 36 months",
                "int_rate": "10.50%", "installment": 325.0, "grade": "b", "sub_grade": "b2",
                "emp_length": "10+ years", "home_ownership": "mortgage", "annual_inc": 80000,
                "verification_status": "Verified", "issue_d": "Jan-2017", "loan_status": "Fully Paid",
                "purpose": "debt_consolidation", "addr_state": "ca", "dti": 15.0,
                "fico_range_low": 700, "fico_range_high": 704,
            },
            {
                "id": "1001", "loan_amnt": 10000, "funded_amnt": 10000, "term": " 36 months",
                "int_rate": "10.50%", "installment": 325.0, "grade": "B", "sub_grade": "B2",
                "emp_length": "10+ years", "home_ownership": "MORTGAGE", "annual_inc": 80000,
                "verification_status": "Verified", "issue_d": "Jan-2017", "loan_status": "Fully Paid",
                "purpose": "debt_consolidation", "addr_state": "CA", "dti": 15.0,
                "fico_range_low": 700, "fico_range_high": 704,
            },
            {
                "id": "1002", "loan_amnt": 20000, "funded_amnt": 20000, "term": " 60 months",
                "int_rate": "22.00%", "installment": 552.0, "grade": "E", "sub_grade": "E1",
                "emp_length": "< 1 year", "home_ownership": "RENT", "annual_inc": 35000,
                "verification_status": "Source Verified", "issue_d": "Feb-2017", "loan_status": "Charged Off",
                "purpose": "small_business", "addr_state": "NY", "dti": 28.0,
                "fico_range_low": 660, "fico_range_high": 664,
            },
            {
                "id": "1003", "loan_amnt": 15000, "funded_amnt": 15000, "term": " 36 months",
                "int_rate": "13.00%", "installment": 505.0, "grade": "C", "sub_grade": "C1",
                "emp_length": None, "home_ownership": "OWN", "annual_inc": -500,
                "verification_status": "Not Verified", "issue_d": "Mar-2018", "loan_status": "Current",
                "purpose": "credit_card", "addr_state": "TX", "dti": 18.0,
                "fico_range_low": 685, "fico_range_high": 689,
            },
            {
                "id": "Total amount funded in policy code 1: 12345", "loan_amnt": np.nan, "funded_amnt": np.nan,
                "term": None, "int_rate": None, "installment": np.nan, "grade": None, "sub_grade": None,
                "emp_length": None, "home_ownership": None, "annual_inc": np.nan,
                "verification_status": None, "issue_d": None, "loan_status": None,
                "purpose": None, "addr_state": None, "dti": np.nan,
                "fico_range_low": np.nan, "fico_range_high": np.nan,
            },
        ])

    def test_target_mapping(self) -> None:
        self.assertEqual(map_loan_status_to_target("Charged Off"), 1.0)
        self.assertEqual(map_loan_status_to_target("Default"), 1.0)
        self.assertEqual(map_loan_status_to_target("Fully Paid"), 0.0)
        self.assertTrue(np.isnan(map_loan_status_to_target("Current")))
        self.assertTrue(np.isnan(map_loan_status_to_target("Late (31-120 days)")))

    def test_cleaning_and_kpis_exclude_ongoing_from_default_rate(self) -> None:
        raw = self._sample_raw_df()
        cleaned, audit = clean_loans_dataframe(raw)
        # Footer removed + 1 duplicate removed -> 3 valid unique loans
        self.assertEqual(len(cleaned), 3)
        self.assertEqual(len(audit), 4)
        # Negative annual_inc sanitized to NaN rather than deleting row
        self.assertTrue(pd.isna(cleaned.loc[cleaned["id"] == "1003", "annual_inc"].iloc[0]))

        featured = engineer_features(cleaned)
        classified, _ = assign_risk_categories(featured)
        kpis = compute_portfolio_kpis(classified)

        self.assertEqual(kpis["total_loans"], 3)
        self.assertEqual(kpis["total_loan_amount"], 45000.0)
        self.assertEqual(kpis["defaulted_loans"], 1)
        self.assertEqual(kpis["fully_paid_loans"], 1)
        self.assertEqual(kpis["matured_loans"], 2)
        self.assertEqual(kpis["unresolved_loans"], 1)
        # Default rate must be 1 / 2 = 50.0%, NOT 1 / 3 = 33.33%
        self.assertAlmostEqual(kpis["default_rate_pct"], 50.0, places=2)
        self.assertAlmostEqual(kpis["fully_paid_rate_pct"], 50.0, places=2)
        self.assertEqual(kpis["defaulted_loan_amount"], 20000.0)

    def test_star_schema_referential_integrity(self) -> None:
        raw = self._sample_raw_df()
        cleaned, _ = clean_loans_dataframe(raw)
        featured = engineer_features(cleaned)
        classified, _ = assign_risk_categories(featured)

        with tempfile.TemporaryDirectory() as tmpdir:
            counts = export_star_schema(classified, tmpdir)
            self.assertEqual(counts["FACT_LOANS"], 3)
            fact = pd.read_csv(Path(tmpdir) / "FACT_LOANS.csv")
            dim_grade = pd.read_csv(Path(tmpdir) / "DIM_GRADE.csv")
            dim_status = pd.read_csv(Path(tmpdir) / "DIM_LOAN_STATUS.csv")
            self.assertTrue(fact["grade_key"].isin(dim_grade["grade_key"]).all())
            self.assertTrue(fact["loan_status_key"].isin(dim_status["loan_status_key"]).all())


if __name__ == "__main__":
    unittest.main()

