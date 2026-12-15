"""End-to-end Python pipeline runner for LendingClub Loan Default Risk Analysis.

Executes only on the real downloaded dataset (`Dataset/raw_data.csv` or
`Dataset/accepted_2007_to_2018Q4.csv`). Generates:
  - Dataset/cleaned_data.csv
  - Dataset/star_schema/*.csv
  - Updated Dataset/data_dictionary.csv (actual missing-value percentages)
  - Documentation/Data_Quality_Report.pdf
  - Documentation/Insights_Summary.pdf
  - Documentation/python_reconciliation_metrics.json
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from loan_analytics import (
    assign_risk_categories,
    clean_loans_dataframe,
    compute_portfolio_kpis,
    engineer_features,
    export_star_schema,
    load_raw_loans,
    resolve_raw_dataset_path,
)
from pdf_reporter import SimplePDFBuilder


def update_data_dictionary_missingness(raw_df: pd.DataFrame, dict_path: Path) -> None:
    """Populate actual missing_value_pct in Dataset/data_dictionary.csv from raw_df."""
    if not dict_path.exists():
        return
    dd = pd.read_csv(dict_path)
    total_rows = len(raw_df)
    if total_rows == 0:
        return
    missing_map = {col: f"{(raw_df[col].isna().sum() / total_rows) * 100:.2f}%" for col in raw_df.columns}
    dd["missing_value_pct"] = dd["column_name"].map(lambda c: missing_map.get(c, "Column not in file"))
    dd.to_csv(dict_path, index=False)


def generate_data_quality_pdf(
    raw_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    audit_steps: list[dict],
    kpis: dict,
    star_counts: dict[str, int],
    output_path: Path,
) -> Path:
    """Generate Documentation/Data_Quality_Report.pdf from actual pipeline execution metrics."""
    pdf = SimplePDFBuilder(doc_title="Loan Default Risk Analysis - Data Quality Report")
    pdf.add_banner(
        tag="Data Engineering & Quality Validation",
        title="Data Quality Validation Report",
        subtitle="Audited record counts, missing-value profile, outlier handling, target validation, and Star Schema checks",
    )

    pdf.add_heading("1. Record Volume & Cleaning Audit Summary")
    pdf.add_table(
        headers=["Metric", "Value"],
        rows=[
            ["Original Raw Row Count", f"{len(raw_df):,}"],
            ["Final Cleaned Row Count", f"{len(clean_df):,}"],
            ["Net Rows Removed", f"{len(raw_df) - len(clean_df):,}"],
            ["Duplicate `id` Count (Raw)", f"{int(raw_df['id'].duplicated().sum()) if 'id' in raw_df.columns else 0:,}"],
            ["Matured Loans (default_flag 0 or 1)", f"{kpis['matured_loans']:,}"],
            ["Ongoing / Unresolved Loans (NULL flag)", f"{kpis['unresolved_loans']:,}"],
        ],
        col_widths=[250, 255],
    )

    pdf.add_heading("2. Step-by-Step Cleaning Audit Log")
    pdf.add_table(
        headers=["Cleaning Step", "Before", "After", "Affected", "Notes"],
        rows=[
            [s["step"], f"{s['rows_before']:,}", f"{s['rows_after']:,}", f"{s['rows_affected']:,}", s["notes"]]
            for s in audit_steps
        ],
        col_widths=[140, 55, 55, 55, 200],
    )

    pdf.add_heading("3. Top Missing-Value Columns (Raw Dataset)")
    miss = (raw_df.isna().mean() * 100.0).sort_values(ascending=False).head(15)
    pdf.add_table(
        headers=["Column", "Missing % (Raw)", "Missing % (Cleaned if Retained)"],
        rows=[
            [
                col,
                f"{pct:.2f}%",
                f"{(clean_df[col].isna().mean() * 100.0):.2f}%" if col in clean_df.columns else "Excluded / Not in Fact",
            ]
            for col, pct in miss.items()
        ],
        col_widths=[180, 140, 185],
    )

    pdf.add_heading("4. Target & Star Schema Referential Integrity Checks")
    pdf.add_table(
        headers=["Check", "Result"],
        rows=[
            ["Defaulted Loans (default_flag = 1)", f"{kpis['defaulted_loans']:,}"],
            ["Fully Paid Loans (default_flag = 0)", f"{kpis['fully_paid_loans']:,}"],
            ["FACT_LOANS Exported Rows", f"{star_counts.get('FACT_LOANS', 0):,}"],
            ["Dimension Table Counts", ", ".join(f"{k}={v:,}" for k, v in star_counts.items() if k != "FACT_LOANS")],
        ],
        col_widths=[200, 305],
    )
    return pdf.save(output_path)


def generate_insights_summary_pdf(clean_df: pd.DataFrame, kpis: dict, output_path: Path) -> Path:
    """Generate Documentation/Insights_Summary.pdf strictly from observed cleaned dataset metrics."""
    matured = clean_df[clean_df["default_flag"].isin([0, 1])]

    def summarize_group(col: str, min_n: int = 30) -> list[list[str]]:
        grp = (
            matured.groupby(col, dropna=False)
            .agg(
                matured_n=("default_flag", "count"),
                defaults=("default_flag", "sum"),
                defaulted_amt=("loan_amnt", lambda s: s[matured.loc[s.index, "default_flag"] == 1].sum()),
                avg_rate=("int_rate", "mean"),
            )
            .reset_index()
        )
        grp["default_rate_pct"] = grp["defaults"] / grp["matured_n"] * 100.0
        grp["flag"] = grp["matured_n"].map(lambda n: "OK" if n >= min_n else f"LOW_N (<{min_n})")
        grp = grp.sort_values("default_rate_pct", ascending=False)
        return [
            [
                str(r[col]),
                f"{int(r['matured_n']):,}",
                f"{int(r['defaults']):,}",
                f"{r['default_rate_pct']:.2f}%",
                f"${r['defaulted_amt']:,.0f}",
                f"{r['avg_rate']:.2f}%",
                r["flag"],
            ]
            for _, r in grp.iterrows()
        ]

    pdf = SimplePDFBuilder(doc_title="Loan Default Risk Analysis - Executive Insights Summary")
    pdf.add_banner(
        tag="Portfolio Risk Findings & Recommendations",
        title="Loan Default Risk Insights Summary",
        subtitle="Empirical findings derived strictly from observed matured LendingClub loan outcomes (correlation != causation)",
    )

    pdf.add_heading("1. Portfolio Headline KPIs")
    pdf.add_table(
        headers=["KPI", "Observed Value"],
        rows=[
            ["Total Valid Loans", f"{kpis['total_loans']:,}"],
            ["Total Originated Principal", f"${kpis['total_loan_amount']:,.2f}"],
            ["Matured Loans (Denominator)", f"{kpis['matured_loans']:,}"],
            ["Defaulted Loans / Rate", f"{kpis['defaulted_loans']:,} ({kpis['default_rate_pct']:.2f}%)"],
            ["Fully Paid Loans / Rate", f"{kpis['fully_paid_loans']:,} ({kpis['fully_paid_rate_pct']:.2f}%)"],
            ["Defaulted Original Principal Exposure", f"${kpis['defaulted_loan_amount']:,.2f}"],
            ["Weighted Avg Interest Rate", f"{kpis['weighted_avg_int_rate_pct']:.2f}%"],
        ],
        col_widths=[240, 265],
    )

    for title, col in [
        ("2. Default Rate by Loan Grade", "grade"),
        ("3. Default Rate by Income Category", "income_category"),
        ("4. Default Rate by Loan Purpose", "purpose"),
        ("5. Default Rate by DTI Category", "dti_category"),
        ("6. Default Rate by Loan Term", "term_category"),
        ("7. Default Rate by Risk Classification", "risk_category"),
    ]:
        if col in matured.columns:
            pdf.add_heading(title)
            pdf.add_table(
                headers=["Segment", "Matured N", "Defaults", "Default %", "Defaulted $", "Avg Rate", "Sample"],
                rows=summarize_group(col),
                col_widths=[115, 62, 55, 60, 88, 55, 70],
            )

    pdf.add_callout(
        "Interpretation & Governance",
        "Higher observed segment default rates indicate historical concentration rather than causal proof. "
        "Segments flagged LOW_N (<30 matured loans) must not drive standalone underwriting changes.",
        warn=True,
    )
    return pdf.save(output_path)


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    raw_path = resolve_raw_dataset_path(project_root)
    print(f"Loading raw dataset from: {raw_path}")
    raw_df = load_raw_loans(raw_path)
    print(f"Raw shape: {raw_df.shape[0]:,} rows x {raw_df.shape[1]} columns")

    update_data_dictionary_missingness(raw_df, project_root / "Dataset" / "data_dictionary.csv")

    clean_df, audit_steps = clean_loans_dataframe(raw_df)
    clean_df = engineer_features(clean_df)
    clean_df, grade_summary = assign_risk_categories(clean_df)

    cleaned_csv = project_root / "Dataset" / "cleaned_data.csv"
    clean_df.to_csv(cleaned_csv, index=False)
    print(f"Saved cleaned dataset: {cleaned_csv} ({len(clean_df):,} rows)")

    star_counts = export_star_schema(clean_df, project_root / "Dataset" / "star_schema")
    kpis = compute_portfolio_kpis(clean_df)

    recon_path = project_root / "Documentation" / "python_reconciliation_metrics.json"
    recon_path.write_text(json.dumps({"kpis": kpis, "star_schema_counts": star_counts}, indent=2), encoding="utf-8")

    dq_pdf = generate_data_quality_pdf(
        raw_df=raw_df,
        clean_df=clean_df,
        audit_steps=[s.to_dict() for s in audit_steps],
        kpis=kpis,
        star_counts=star_counts,
        output_path=project_root / "Documentation" / "Data_Quality_Report.pdf",
    )
    ins_pdf = generate_insights_summary_pdf(
        clean_df=clean_df,
        kpis=kpis,
        output_path=project_root / "Documentation" / "Insights_Summary.pdf",
    )
    print(f"Generated reports: {dq_pdf.name}, {ins_pdf.name}")
    print("Portfolio KPIs:", json.dumps(kpis, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

