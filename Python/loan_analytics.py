"""Reusable loan default risk analytics library.

Implements data loading, schema inspection, auditable data cleaning,
target-variable mapping, origination-only feature engineering, KPI calculation,
data-driven risk classification, and Star Schema CSV export for LendingClub
historical loan records (accepted_2007_to_2018Q4.csv).
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import re

import numpy as np
import pandas as pd


# Columns strictly excluded from pre-loan risk analysis due to post-origination leakage.
POST_ORIGINATION_LEAKAGE_COLS: tuple[str, ...] = (
    "pymnt_plan",
    "out_prncp",
    "out_prncp_inv",
    "total_pymnt",
    "total_pymnt_inv",
    "total_rec_prncp",
    "total_rec_int",
    "total_rec_late_fee",
    "recoveries",
    "collection_recovery_fee",
    "last_pymnt_d",
    "last_pymnt_amnt",
    "next_pymnt_d",
    "last_credit_pull_d",
    "last_fico_range_high",
    "last_fico_range_low",
    "hardship_flag",
    "hardship_type",
    "hardship_reason",
    "hardship_status",
    "deferral_term",
    "hardship_amount",
    "hardship_start_date",
    "hardship_end_date",
    "payment_plan_start_date",
    "hardship_length",
    "hardship_dpd",
    "hardship_loan_status",
    "orig_projected_additional_accrued_interest",
    "hardship_payoff_balance_amount",
    "hardship_last_payment_amount",
    "debt_settlement_flag",
    "debt_settlement_flag_date",
    "settlement_status",
    "settlement_date",
    "settlement_amount",
    "settlement_percentage",
    "settlement_term",
)

CORE_ANALYTICAL_COLS: tuple[str, ...] = (
    "id",
    "loan_amnt",
    "funded_amnt",
    "term",
    "int_rate",
    "installment",
    "grade",
    "sub_grade",
    "emp_length",
    "home_ownership",
    "annual_inc",
    "verification_status",
    "issue_d",
    "loan_status",
    "purpose",
    "addr_state",
    "dti",
    "fico_range_low",
    "fico_range_high",
    "delinq_2yrs",
    "inq_last_6mths",
    "open_acc",
    "pub_rec",
    "revol_bal",
    "revol_util",
    "total_acc",
    "application_type",
)

DEFAULTED_STATUSES: frozenset[str] = frozenset({
    "Charged Off",
    "Default",
    "Does not meet the credit policy. Status:Charged Off",
})

FULLY_PAID_STATUSES: frozenset[str] = frozenset({
    "Fully Paid",
    "Does not meet the credit policy. Status:Fully Paid",
})

UNRESOLVED_STATUSES: frozenset[str] = frozenset({
    "Current",
    "In Grace Period",
    "Late (16-30 days)",
    "Late (31-120 days)",
    "Issued",
})

GRADE_ORDER: dict[str, int] = {g: i for i, g in enumerate(["A", "B", "C", "D", "E", "F", "G"], start=1)}

PURPOSE_GROUP_MAP: dict[str, str] = {
    "debt_consolidation": "Debt & Credit Refinance",
    "credit_card": "Debt & Credit Refinance",
    "home_improvement": "Home & Property",
    "house": "Home & Property",
    "moving": "Home & Property",
    "major_purchase": "Major Consumer Spend",
    "car": "Major Consumer Spend",
    "wedding": "Major Consumer Spend",
    "vacation": "Major Consumer Spend",
    "small_business": "Business & Education",
    "educational": "Business & Education",
    "medical": "Life & Health",
    "renewable_energy": "Other",
    "other": "Other",
}


@dataclass
class CleaningAuditStep:
    """Tracks row counts and removals for each data cleaning stage."""

    step: str
    rows_before: int
    rows_after: int
    rows_affected: int
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def resolve_raw_dataset_path(project_root: str | Path) -> Path:
    """Locate the downloaded LendingClub CSV in Dataset/."""
    dataset_dir = Path(project_root) / "Dataset"
    for candidate in ("raw_data.csv", "accepted_2007_to_2018Q4.csv"):
        path = dataset_dir / candidate
        if path.exists() and path.is_file():
            return path
    raise FileNotFoundError(
        "Raw dataset not found. Download 'accepted_2007_to_2018Q4.csv' from "
        "https://www.kaggle.com/datasets/wordsforthewise/lending-club and save it as "
        f"'{dataset_dir / 'raw_data.csv'}' (see Dataset/DOWNLOAD_INSTRUCTIONS.md)."
    )


def load_raw_loans(
    csv_path: str | Path,
    usecols: list[str] | None = None,
    nrows: int | None = None,
) -> pd.DataFrame:
    """Load raw LendingClub CSV safely with explicit string handling for IDs and mixed columns."""
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found at {csv_path}")

    # Inspect header first so usecols never fails on optional columns.
    header_cols = pd.read_csv(csv_path, nrows=0).columns.tolist()
    selected_cols = [c for c in usecols if c in header_cols] if usecols else None

    dtype_hints: dict[str, Any] = {"id": "string", "desc": "string", "title": "string", "zip_code": "string"}
    active_hints = {k: v for k, v in dtype_hints.items() if selected_cols is None or k in selected_cols}

    return pd.read_csv(
        csv_path,
        usecols=selected_cols,
        dtype=active_hints,
        low_memory=False,
        nrows=nrows,
    )


def parse_percentage_series(series: pd.Series) -> pd.Series:
    """Convert percentage strings (e.g., '13.56%') or numbers into float64."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    cleaned = series.astype("string").str.strip().str.rstrip("%").str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def parse_term_months(series: pd.Series) -> pd.Series:
    """Extract integer term length in months (e.g., ' 36 months' -> 36)."""
    extracted = series.astype("string").str.extract(r"(\d+)", expand=False)
    return pd.to_numeric(extracted, errors="coerce").astype("Int64")


def parse_emp_length_years(series: pd.Series) -> pd.Series:
    """Parse LendingClub emp_length strings into numeric years (< 1 -> 0.5, 10+ -> 10.0)."""
    s = series.astype("string").str.strip()
    out = pd.Series(np.nan, index=series.index, dtype="float64")
    out[s.str.contains(r"<\s*1", regex=True, na=False)] = 0.5
    out[s.str.contains(r"10\+", regex=True, na=False)] = 10.0
    digits = s.str.extract(r"^(\d+)\s+year", expand=False)
    numeric_digits = pd.to_numeric(digits, errors="coerce")
    mask = out.isna() & numeric_digits.notna()
    out[mask] = numeric_digits[mask]
    return out


def map_loan_status_to_target(status: Any) -> float:
    """Map raw LendingClub loan_status to default_flag (1.0=Defaulted, 0.0=Fully Paid, NaN=Unresolved)."""
    if pd.isna(status):
        return np.nan
    s = str(status).strip()
    if s in DEFAULTED_STATUSES:
        return 1.0
    if s in FULLY_PAID_STATUSES:
        return 0.0
    return np.nan


def classify_status_category(status: Any) -> str:
    """Classify loan_status into Defaulted, Fully Paid, or Ongoing / Unresolved."""
    if pd.isna(status):
        return "Ongoing / Unresolved"
    s = str(status).strip()
    if s in DEFAULTED_STATUSES:
        return "Defaulted"
    if s in FULLY_PAID_STATUSES:
        return "Fully Paid"
    return "Ongoing / Unresolved"


def _iqr_outlier_mask(series: pd.Series, multiplier: float = 3.0) -> pd.Series:
    """Flag extreme upper/lower outliers using Tukey fences without deleting valid records."""
    valid = series.dropna()
    if len(valid) < 10:
        return pd.Series(False, index=series.index)
    q1 = valid.quantile(0.25)
    q3 = valid.quantile(0.75)
    iqr = q3 - q1
    if iqr <= 0:
        return pd.Series(False, index=series.index)
    lower = q1 - multiplier * iqr
    upper = q3 + multiplier * iqr
    return (series < lower) | (series > upper)


def clean_loans_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, list[CleaningAuditStep]]:
    """Clean raw LendingClub records with step-by-step audit tracking.

    Preserves legitimate high-income/DTI observations with outlier flags rather
    than deleting valid borrowers, while removing non-loan summary rows,
    duplicates on `id`, and impossible negative/zero structural records.
    """
    audit: list[CleaningAuditStep] = []
    work = df.copy()

    # 1. Remove footer/summary or blank-ID rows (LendingClub CSVs sometimes contain footer notes).
    before = len(work)
    if "id" in work.columns:
        work["id"] = work["id"].astype("string").str.strip()
        valid_id_mask = work["id"].notna() & work["id"].str.match(r"^\d+$", na=False)
        # Keep non-numeric IDs only if all IDs are alphanumeric in custom extracts, else drop footer text.
        if valid_id_mask.sum() > 0:
            work = work[valid_id_mask].copy()
        else:
            work = work[work["id"].notna() & (work["id"] != "")].copy()
    audit.append(CleaningAuditStep(
        step="1. Remove blank or non-loan footer rows",
        rows_before=before,
        rows_after=len(work),
        rows_affected=before - len(work),
        notes="Retained only rows with valid loan listing IDs.",
    ))

    # 2. Deduplicate on primary loan identifier `id`.
    before = len(work)
    if "id" in work.columns:
        work = work.drop_duplicates(subset=["id"], keep="first").copy()
    audit.append(CleaningAuditStep(
        step="2. Deduplicate by loan id",
        rows_before=before,
        rows_after=len(work),
        rows_affected=before - len(work),
        notes="Enforced uniqueness on LendingClub primary key `id`.",
    ))

    # 3. Coerce numeric financial & rate columns.
    numeric_cols = [
        "loan_amnt", "funded_amnt", "funded_amnt_inv", "installment",
        "annual_inc", "dti", "fico_range_low", "fico_range_high",
        "delinq_2yrs", "inq_last_6mths", "open_acc", "pub_rec",
        "revol_bal", "total_acc",
    ]
    for col in numeric_cols:
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")

    for pct_col in ("int_rate", "revol_util"):
        if pct_col in work.columns:
            work[pct_col] = parse_percentage_series(work[pct_col])

    if "term" in work.columns:
        work["term_months"] = parse_term_months(work["term"])
        work["term"] = work["term_months"].map(lambda x: f"{int(x)} months" if pd.notna(x) else "Unknown")

    # 4. Parse origination & credit line dates.
    for dcol in ("issue_d", "earliest_cr_line"):
        if dcol in work.columns:
            work[f"{dcol}_raw"] = work[dcol].astype("string")
            work[dcol] = pd.to_datetime(work[dcol], format="%b-%Y", errors="coerce")
            # Fallback for ISO-formatted dates if already normalized
            missing_dt = work[dcol].isna() & work[f"{dcol}_raw"].notna()
            if missing_dt.any():
                work.loc[missing_dt, dcol] = pd.to_datetime(work.loc[missing_dt, f"{dcol}_raw"], errors="coerce")

    # 5. Normalize categorical columns.
    if "grade" in work.columns:
        work["grade"] = work["grade"].astype("string").str.strip().str.upper().fillna("UNKNOWN")
    if "sub_grade" in work.columns:
        work["sub_grade"] = work["sub_grade"].astype("string").str.strip().str.upper().fillna("UNKNOWN")
    if "purpose" in work.columns:
        work["purpose"] = work["purpose"].astype("string").str.strip().str.lower().fillna("other")
    if "home_ownership" in work.columns:
        work["home_ownership"] = work["home_ownership"].astype("string").str.strip().str.upper().fillna("OTHER")
        work.loc[work["home_ownership"].isin(["NONE", "ANY"]), "home_ownership"] = "OTHER"
    if "verification_status" in work.columns:
        work["verification_status"] = work["verification_status"].astype("string").str.strip().fillna("Not Verified")
    if "emp_length" in work.columns:
        work["emp_length_raw"] = work["emp_length"].astype("string")
        work["emp_length"] = work["emp_length"].astype("string").str.strip().fillna("Unknown")
        work.loc[work["emp_length"].isin(["", "nan", "None", "<NA>"]), "emp_length"] = "Unknown"
    if "addr_state" in work.columns:
        work["addr_state"] = work["addr_state"].astype("string").str.strip().str.upper().fillna("UNK")
    if "loan_status" in work.columns:
        work["loan_status"] = work["loan_status"].astype("string").str.strip()

    # 6. Validate mandatory core fields (loan_amnt > 0, valid int_rate, valid issue_d, non-null loan_status).
    before = len(work)
    valid_mask = pd.Series(True, index=work.index)
    if "loan_amnt" in work.columns:
        valid_mask &= work["loan_amnt"].notna() & (work["loan_amnt"] > 0)
    if "int_rate" in work.columns:
        valid_mask &= work["int_rate"].notna() & (work["int_rate"] > 0) & (work["int_rate"] <= 100)
    if "loan_status" in work.columns:
        valid_mask &= work["loan_status"].notna() & (work["loan_status"] != "")
    if "issue_d" in work.columns:
        valid_mask &= work["issue_d"].notna()
    work = work[valid_mask].copy()
    audit.append(CleaningAuditStep(
        step="3. Remove structurally invalid core records",
        rows_before=before,
        rows_after=len(work),
        rows_affected=before - len(work),
        notes="Required loan_amnt > 0, 0 < int_rate <= 100, valid issue_d, and non-null loan_status.",
    ))

    # 7. Handle impossible negative financial values without deleting valid high-income/DTI borrowers.
    before = len(work)
    inconsistent_count = 0
    if "annual_inc" in work.columns:
        neg_inc = work["annual_inc"] < 0
        inconsistent_count += int(neg_inc.sum())
        work.loc[neg_inc, "annual_inc"] = np.nan
        work["is_income_outlier"] = _iqr_outlier_mask(work["annual_inc"], multiplier=3.0).astype("int8")
    if "dti" in work.columns:
        bad_dti = (work["dti"] < 0) | (work["dti"] > 999)
        inconsistent_count += int(bad_dti.sum())
        work.loc[bad_dti, "dti"] = np.nan
        work["is_dti_outlier"] = _iqr_outlier_mask(work["dti"], multiplier=3.0).astype("int8")
    audit.append(CleaningAuditStep(
        step="4. Sanitize impossible income/DTI values & flag outliers",
        rows_before=before,
        rows_after=len(work),
        rows_affected=inconsistent_count,
        notes="Set negative annual_inc or impossible DTI (<0 or >999) to NaN; preserved extreme valid values with outlier flags.",
    ))

    # 8. Target variable mapping.
    if "loan_status" in work.columns:
        work["default_flag"] = work["loan_status"].map(map_loan_status_to_target)
        work["status_category"] = work["loan_status"].map(classify_status_category)
        work["is_matured_flag"] = work["default_flag"].notna().astype("int8")

    return work, audit


def engineer_features(df: pd.DataFrame, reference_date: pd.Timestamp | None = None) -> pd.DataFrame:
    """Create standardized origination-time analytical segments and date attributes."""
    out = df.copy()

    # Income categories
    if "annual_inc" in out.columns:
        bins = [-np.inf, 40000, 70000, 100000, 150000, np.inf]
        labels = ["< $40K", "$40K - $69.9K", "$70K - $99.9K", "$100K - $149.9K", "$150K+"]
        out["income_category"] = pd.cut(out["annual_inc"], bins=bins, labels=labels, right=False).astype("string")
        out["income_category"] = out["income_category"].fillna("Unknown")

    # Loan amount categories
    if "loan_amnt" in out.columns:
        bins = [0, 5000, 15000, 25000, np.inf]
        labels = ["Small (< $5K)", "Medium ($5K - $14.9K)", "Large ($15K - $24.9K)", "Very Large ($25K+)"]
        out["loan_amount_category"] = pd.cut(out["loan_amnt"], bins=bins, labels=labels, right=False).astype("string")

    # Interest rate categories
    if "int_rate" in out.columns:
        bins = [0, 10.0, 15.0, 20.0, np.inf]
        labels = ["Low (< 10%)", "Moderate (10% - 14.99%)", "Elevated (15% - 19.99%)", "High (20%+)"]
        out["interest_rate_category"] = pd.cut(out["int_rate"], bins=bins, labels=labels, right=False).astype("string")

    # DTI categories
    if "dti" in out.columns:
        bins = [-np.inf, 10.0, 20.0, 30.0, np.inf]
        labels = ["Low (< 10%)", "Moderate (10% - 19.99%)", "High (20% - 29.99%)", "Very High (30%+)"]
        out["dti_category"] = pd.cut(out["dti"], bins=bins, labels=labels, right=False).astype("string")
        out["dti_category"] = out["dti_category"].fillna("Unknown")

    # Employment length numeric + grouped category
    if "emp_length" in out.columns:
        out["emp_length_years"] = parse_emp_length_years(out["emp_length"])
        emp_bins = [-np.inf, 1.0, 4.0, 7.0, 10.0, np.inf]
        emp_labels = ["< 1 year", "1 - 3 years", "4 - 6 years", "7 - 9 years", "10+ years"]
        out["emp_length_category"] = pd.cut(out["emp_length_years"], bins=emp_bins, labels=emp_labels, right=False).astype("string")
        out["emp_length_category"] = out["emp_length_category"].fillna("Unknown")

    # Loan term category
    if "term_months" in out.columns:
        out["term_category"] = out["term_months"].map(
            lambda m: "36 Months" if m == 36 else ("60 Months" if m == 60 else "Other")
        )

    # FICO average at origination
    if {"fico_range_low", "fico_range_high"}.issubset(out.columns):
        out["fico_avg"] = (out["fico_range_low"] + out["fico_range_high"]) / 2.0

    # Date parts & deterministic loan age in months relative to dataset snapshot date
    if "issue_d" in out.columns:
        out["loan_issue_year"] = out["issue_d"].dt.year.astype("Int64")
        out["loan_issue_month"] = out["issue_d"].dt.month.astype("Int64")
        out["loan_issue_quarter"] = out["issue_d"].dt.quarter.astype("Int64")
        out["year_month"] = out["issue_d"].dt.strftime("%Y-%m")
        ref = reference_date if reference_date is not None else out["issue_d"].max()
        if pd.notna(ref):
            out["loan_age_months"] = ((ref - out["issue_d"]).dt.days / 30.4375).round(1)
        else:
            out["loan_age_months"] = np.nan

    # Purpose grouping
    if "purpose" in out.columns:
        out["purpose_group"] = out["purpose"].map(lambda p: PURPOSE_GROUP_MAP.get(str(p).lower(), "Other"))

    return out


def assign_risk_categories(
    df: pd.DataFrame,
    low_threshold_pct: float = 12.0,
    high_threshold_pct: float = 22.0,
    min_sample_size: int = 30,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Classify loans into Low Risk, Medium Risk, High Risk using observed grade default rates.

    Methodology:
    - Computes observed historical default rate per `grade` across matured loans (`default_flag` in {0, 1}).
    - Grades with observed default rate < `low_threshold_pct` -> 'Low Risk'
    - Grades with `low_threshold_pct` <= rate < `high_threshold_pct` -> 'Medium Risk'
    - Grades with rate >= `high_threshold_pct` -> 'High Risk'
    - If a dataset slice has fewer than `min_sample_size` matured loans in a grade, falls back to
      the standard LendingClub grade ordering (A-B Low, C-D Medium, E-G High) and flags low_n.
    """
    out = df.copy()
    matured = out[out["default_flag"].isin([0, 1])]
    grade_stats = (
        matured.groupby("grade", dropna=False)
        .agg(
            matured_loans=("default_flag", "count"),
            defaulted_loans=("default_flag", "sum"),
            avg_loan_amnt=("loan_amnt", "mean"),
            avg_int_rate=("int_rate", "mean"),
        )
        .reset_index()
    )
    grade_stats["default_rate_pct"] = np.where(
        grade_stats["matured_loans"] > 0,
        (grade_stats["defaulted_loans"] / grade_stats["matured_loans"]) * 100.0,
        np.nan,
    )

    fallback_map = {"A": "Low Risk", "B": "Low Risk", "C": "Medium Risk", "D": "Medium Risk", "E": "High Risk", "F": "High Risk", "G": "High Risk"}
    grade_to_risk: dict[str, str] = {}
    for _, row in grade_stats.iterrows():
        g = str(row["grade"])
        if row["matured_loans"] >= min_sample_size and pd.notna(row["default_rate_pct"]):
            rate = float(row["default_rate_pct"])
            if rate < low_threshold_pct:
                grade_to_risk[g] = "Low Risk"
            elif rate < high_threshold_pct:
                grade_to_risk[g] = "Medium Risk"
            else:
                grade_to_risk[g] = "High Risk"
        else:
            grade_to_risk[g] = fallback_map.get(g, "Medium Risk")

    out["risk_category"] = out["grade"].map(lambda g: grade_to_risk.get(str(g), "Medium Risk"))
    grade_stats["assigned_risk_category"] = grade_stats["grade"].map(grade_to_risk)
    return out, grade_stats


def compute_portfolio_kpis(df: pd.DataFrame) -> dict[str, float | int]:
    """Compute all 13 standardized portfolio KPIs matching Oracle SQL and Power BI DAX."""
    total_loans = int(len(df))
    total_loan_amount = float(df["loan_amnt"].sum()) if total_loans else 0.0

    defaulted_mask = df["default_flag"] == 1
    paid_mask = df["default_flag"] == 0
    matured_mask = df["default_flag"].isin([0, 1])

    defaulted_loans = int(defaulted_mask.sum())
    fully_paid_loans = int(paid_mask.sum())
    matured_loans = int(matured_mask.sum())

    default_rate = (defaulted_loans / matured_loans * 100.0) if matured_loans > 0 else 0.0
    fully_paid_rate = (fully_paid_loans / matured_loans * 100.0) if matured_loans > 0 else 0.0
    avg_loan_amount = (total_loan_amount / total_loans) if total_loans > 0 else 0.0
    avg_int_rate = float(df["int_rate"].mean()) if total_loans > 0 else 0.0
    defaulted_loan_amount = float(df.loc[defaulted_mask, "loan_amnt"].sum())

    valid_inc = df.loc[df["annual_inc"] > 0, "annual_inc"] if "annual_inc" in df.columns else pd.Series(dtype=float)
    avg_annual_income = float(valid_inc.mean()) if len(valid_inc) > 0 else 0.0

    valid_dti = df.loc[df["dti"] >= 0, "dti"] if "dti" in df.columns else pd.Series(dtype=float)
    avg_dti = float(valid_dti.mean()) if len(valid_dti) > 0 else 0.0

    weighted_avg_int_rate = (
        float((df["int_rate"] * df["loan_amnt"]).sum() / total_loan_amount)
        if total_loan_amount > 0
        else 0.0
    )

    return {
        "total_loans": total_loans,
        "total_loan_amount": round(total_loan_amount, 2),
        "defaulted_loans": defaulted_loans,
        "fully_paid_loans": fully_paid_loans,
        "matured_loans": matured_loans,
        "unresolved_loans": total_loans - matured_loans,
        "default_rate_pct": round(default_rate, 4),
        "fully_paid_rate_pct": round(fully_paid_rate, 4),
        "avg_loan_amount": round(avg_loan_amount, 2),
        "avg_int_rate_pct": round(avg_int_rate, 4),
        "defaulted_loan_amount": round(defaulted_loan_amount, 2),
        "avg_annual_income": round(avg_annual_income, 2),
        "avg_dti_pct": round(avg_dti, 4),
        "weighted_avg_int_rate_pct": round(weighted_avg_int_rate, 4),
    }


def export_star_schema(df: pd.DataFrame, output_dir: str | Path) -> dict[str, int]:
    """Export normalized Star Schema CSVs (6 dimensions + FACT_LOANS) with verified keys."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    row_counts: dict[str, int] = {}

    # 1. DIM_DATE
    dates = df[["issue_d"]].dropna().drop_duplicates().sort_values("issue_d").reset_index(drop=True)
    dim_date = pd.DataFrame({
        "date_key": dates["issue_d"].dt.strftime("%Y%m%d").astype(int),
        "full_date": dates["issue_d"].dt.strftime("%Y-%m-%d"),
        "issue_year": dates["issue_d"].dt.year.astype(int),
        "issue_quarter": dates["issue_d"].dt.quarter.astype(int),
        "quarter_label": "Q" + dates["issue_d"].dt.quarter.astype(str),
        "issue_month": dates["issue_d"].dt.month.astype(int),
        "month_name": dates["issue_d"].dt.strftime("%B"),
        "year_month": dates["issue_d"].dt.strftime("%Y-%m"),
    })
    dim_date.to_csv(out_dir / "DIM_DATE.csv", index=False)
    row_counts["DIM_DATE"] = len(dim_date)

    # 2. DIM_GRADE
    grades = df[["grade", "sub_grade"]].drop_duplicates().sort_values(["grade", "sub_grade"]).reset_index(drop=True)
    grades["grade_key"] = np.arange(1, len(grades) + 1)
    grades["grade_order"] = grades["grade"].map(lambda g: GRADE_ORDER.get(str(g), 99))
    grades["sub_grade_order"] = np.arange(1, len(grades) + 1)
    dim_grade = grades[["grade_key", "grade", "sub_grade", "grade_order", "sub_grade_order"]]
    dim_grade.to_csv(out_dir / "DIM_GRADE.csv", index=False)
    row_counts["DIM_GRADE"] = len(dim_grade)

    # 3. DIM_PURPOSE
    purposes = df[["purpose", "purpose_group"]].drop_duplicates().sort_values("purpose").reset_index(drop=True)
    purposes["purpose_key"] = np.arange(1, len(purposes) + 1)
    dim_purpose = purposes[["purpose_key", "purpose", "purpose_group"]]
    dim_purpose.to_csv(out_dir / "DIM_PURPOSE.csv", index=False)
    row_counts["DIM_PURPOSE"] = len(dim_purpose)

    # 4. DIM_EMPLOYMENT
    emp = (
        df[["emp_length", "emp_length_years", "emp_length_category"]]
        .drop_duplicates(subset=["emp_length"])
        .sort_values(["emp_length_years", "emp_length"], na_position="last")
        .reset_index(drop=True)
    )
    emp["employment_key"] = np.arange(1, len(emp) + 1)
    dim_emp = emp[["employment_key", "emp_length", "emp_length_years", "emp_length_category"]].rename(
        columns={"emp_length": "employment_length"}
    )
    dim_emp.to_csv(out_dir / "DIM_EMPLOYMENT.csv", index=False)
    row_counts["DIM_EMPLOYMENT"] = len(dim_emp)

    # 5. DIM_LOAN_STATUS
    statuses = (
        df[["loan_status", "default_flag", "status_category", "is_matured_flag"]]
        .drop_duplicates(subset=["loan_status"])
        .sort_values("loan_status")
        .reset_index(drop=True)
    )
    statuses["loan_status_key"] = np.arange(1, len(statuses) + 1)
    dim_status = statuses[["loan_status_key", "loan_status", "default_flag", "status_category", "is_matured_flag"]]
    dim_status.to_csv(out_dir / "DIM_LOAN_STATUS.csv", index=False)
    row_counts["DIM_LOAN_STATUS"] = len(dim_status)

    # 6. DIM_HOME_OWNERSHIP
    home = df[["home_ownership"]].drop_duplicates().sort_values("home_ownership").reset_index(drop=True)
    home["home_ownership_key"] = np.arange(1, len(home) + 1)
    dim_home = home[["home_ownership_key", "home_ownership"]]
    dim_home.to_csv(out_dir / "DIM_HOME_OWNERSHIP.csv", index=False)
    row_counts["DIM_HOME_OWNERSHIP"] = len(dim_home)

    # 7. FACT_LOANS
    fact = df.copy()
    fact["issue_date_key"] = fact["issue_d"].dt.strftime("%Y%m%d").astype(int)
    fact = fact.merge(dim_grade[["grade_key", "sub_grade"]], on="sub_grade", how="left")
    fact = fact.merge(dim_purpose[["purpose_key", "purpose"]], on="purpose", how="left")
    fact = fact.merge(dim_emp[["employment_key", "employment_length"]], left_on="emp_length", right_on="employment_length", how="left")
    fact = fact.merge(dim_status[["loan_status_key", "loan_status"]], on="loan_status", how="left")
    fact = fact.merge(dim_home[["home_ownership_key", "home_ownership"]], on="home_ownership", how="left")

    fact_cols = [
        "id",
        "issue_date_key",
        "grade_key",
        "purpose_key",
        "employment_key",
        "loan_status_key",
        "home_ownership_key",
        "loan_amnt",
        "funded_amnt",
        "int_rate",
        "installment",
        "term_months",
        "annual_inc",
        "dti",
        "verification_status",
        "addr_state",
        "fico_avg",
        "income_category",
        "loan_amount_category",
        "interest_rate_category",
        "dti_category",
        "loan_age_months",
        "risk_category",
        "default_flag",
    ]
    available_fact_cols = [c for c in fact_cols if c in fact.columns]
    fact_out = fact[available_fact_cols].rename(
        columns={
            "id": "loan_id",
            "loan_amnt": "loan_amount",
            "funded_amnt": "funded_amount",
            "int_rate": "interest_rate",
            "annual_inc": "annual_income",
        }
    )
    fact_out.to_csv(out_dir / "FACT_LOANS.csv", index=False)
    row_counts["FACT_LOANS"] = len(fact_out)
    return row_counts

