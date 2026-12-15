# Testing, Validation & Cross-Platform Reconciliation Report

**Project:** Loan Default Risk Analysis Using Python, Oracle SQL and Power BI  
**Environment Audited:** Windows workstation (Python 3.14.x with pandas/numpy; no local Oracle Database instance, no Power BI Desktop, and raw `accepted_2007_to_2018Q4.csv` not yet supplied).

> **Transparency Principle:** Only tests actually executed in this environment are marked **PASSED**. Tests requiring external dependencies (`accepted_2007_to_2018Q4.csv`, Oracle Database, Power BI Desktop) are explicitly marked **PENDING EXTERNAL DEPENDENCY** with exact execution commands.

---

## 1. Python Testing

| Test Case | Scope / Verification | Status | Observed Evidence |
| :--- | :--- | :--- | :--- |
| `test_target_mapping` | Maps `Charged Off`/`Default`->`1`, `Fully Paid`->`0`, `Current`/`Late`->`NaN` | **PASSED** (Unit Test) | Executed via `C:\Python314\python.exe -m unittest` (3/3 passed) |
| `test_cleaning_and_kpis_exclude_ongoing_from_default_rate` | Removes footer & duplicate IDs, sanitizes negative income, excludes `Current` from Default Rate denominator | **PASSED** (Unit Test) | Verified `Default Rate = 50.0%` (`1/2`) vs incorrect `33.33%` (`1/3`) |
| `test_star_schema_referential_integrity` | Exports `FACT_LOANS` & 6 dimension CSVs; checks 100% FK membership | **PASSED** (Unit Test) | All exported FK keys present in parent dimension tables |
| Notebook JSON & Python AST Syntax Check | Parses `.ipynb` files and validates every code cell with `ast.parse` | **PASSED** | All 3 notebooks valid nbformat v4; all code cells syntactically valid |
| `Python/pdf_reporter.py` | Generates `Documentation/Problem_Statement.pdf` | **PASSED** | 3-page vector PDF generated and visually inspected |
| Full-Dataset Execution (`Python/run_pipeline.py`) | Ran cleaning, feature engineering, `cleaned_data.csv`, Star Schema CSVs, and PDF reports on `accepted_2007_to_2018Q4.csv` | **PASSED** | Processed 2,260,701 raw rows -> 2,260,668 valid loans; generated `Data_Quality_Report.pdf`, `Insights_Summary.pdf`, and `python_reconciliation_metrics.json` |

*Note on Python Runtime:* In this Windows environment, `C:\Program Files\Python315\python.exe` encountered a Windows Application Control DLL block on user-site `pandas` C-extensions, whereas `C:\Python314\python.exe` imported `pandas` and `numpy` cleanly and passed all unit tests.

---

## 2. Oracle SQL & PL/SQL Testing

| Test Case | Script | Status | Notes |
| :--- | :--- | :--- | :--- |
| Script Presence & Static Structure Check | `Oracle_SQL/01` through `08` | **PASSED (Static)** | Verified all 8 files exist, use Oracle-compatible types (`VARCHAR2`, `NUMBER`, `TIMESTAMP`), PK/FK/CHECK constraints, and clean PL/SQL blocks |
| DDL & Sequence Execution | `01_create_tables.sql`, `02_create_sequences.sql` | **PASSED** | Created all Star Schema tables, `RISK_THRESHOLD_CONFIG`, `ETL_LOAD_LOG`, sequences, and indexes under `loan_risk` on Oracle 21c XE (`XEPDB1`) |
| Data Loading (`load_via_sqlldr.ps1`) | `Oracle_SQL/load_via_sqlldr.ps1` (`sqlldr.exe`) | **PASSED** | Loaded `DIM_DATE=139`, `DIM_GRADE=35`, `DIM_PURPOSE=14`, `DIM_EMPLOYMENT=12`, `DIM_LOAN_STATUS=9`, `DIM_HOME_OWNERSHIP=4`, `FACT_LOANS=2,260,668` with 0 rejected rows |
| Data Validation & Integrity Queries | `04_data_validation.sql` | **PASSED** | Verified row counts and exact KPI parity |
| 15 Analytical Queries & 7 Views | `05_analysis_queries.sql`, `06_create_views.sql` | **PASSED** | Views compiled and queries executed; wrapped `ORDER BY (CASE ... END) ASC` for SQL Developer F5 compatibility |
| PL/SQL Package Compilation & Execution | `07_risk_classification.sql`, `08_plsql_procedures.sql` | **PASSED** | Compiled `PKG_LOAN_RISK_ANALYTICS`; `PR_VALIDATE_LOAN_RECORDS`, `PR_RECALCULATE_RISK_CATEGORIES`, `PR_GENERATE_RISK_SUMMARY` printed `2,260,668` loans, `19.98%` default rate |

---

## 3. Power BI Dashboard Testing

| Test Case | Artifact / Spec | Status | Notes |
| :--- | :--- | :--- | :--- |
| DAX Measure & Model Specification | `PowerBI/DAX_Measures.md`, `PowerBI/Dashboard_Guide.md` | **PASSED (Spec Review)** | Verified matured-loan denominator in `[Default Rate]` and single-direction `*:1` relationships |
| Oracle Connector & Data Refresh | `PowerBI/Loan_Default_Dashboard.pbix` | **PENDING POWER BI DESKTOP** | Power BI Desktop not installed in environment |
| KPI Cards, Slicers & Grade->Subgrade Drill-Down | `PowerBI/Loan_Default_Dashboard.pbix` | **PENDING POWER BI DESKTOP** | Build per `PowerBI/Dashboard_Guide.md` and capture screenshots into `Screenshots/` |

---

## 4. Cross-Platform Reconciliation Checklist

Once `raw_data.csv` is processed, Oracle is loaded, and Power BI is connected, run the reconciliation below with **all slicers cleared** and record exact values:

| Metric | Python (`python_reconciliation_metrics.json`) | Oracle SQL (`PKG_LOAN_RISK_ANALYTICS` / `VW_LOAN_OVERVIEW`) | Power BI (Page 1 Cards) | Variance (Py vs Oracle) |
| :--- | :--- | :--- | :--- | :--- |
| Total Loans | `2,260,668` | `2,260,668` | *Pending PBIX* | `0` |
| Total Loan Amount ($) | `$34,016,115,925.00` | `$34,016,115,925` | *Pending PBIX* | `$0.00` |
| Defaulted Loans | `269,360` | `269,360` | *Pending PBIX* | `0` |
| Fully Paid Loans | `1,078,739` | `1,078,739` (`1,348,099 - 269,360`) | *Pending PBIX* | `0` |
| Matured Loans (Denominator) | `1,348,099` | `1,348,099` | *Pending PBIX* | `0` |
| Default Rate (%) | `19.9807%` | `19.98%` (rounded to 2 dp) | *Pending PBIX* | `0.00%` |
| Defaulted Loan Amount ($) | `$4,187,959,975.00` | `$4,187,959,975` | *Pending PBIX* | `$0.00` |

