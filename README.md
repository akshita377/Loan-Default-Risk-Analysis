# Loan Default Risk Analysis Platform (`LoanRisk Analytics`)

[![Live Website](https://img.shields.io/badge/LIVE_WEBSITE-OPEN_DASHBOARD-00C853?style=for-the-badge)](https://loan-default-risk-analysis-gxappdauryndmo5aeh6zghr.streamlit.app/)
[![Streamlit App](https://img.shields.io/badge/STREAMLIT-CLOUD_DEPLOYED-FF4B4B?style=for-the-badge)](https://loan-default-risk-analysis-gxappdauryndmo5aeh6zghr.streamlit.app/)
[![Oracle SQL](https://img.shields.io/badge/DATABASE-ORACLE_21c_XE_%2B_SQLITE-142B4A?style=for-the-badge)](Oracle_SQL/)
[![Unit Tests](https://img.shields.io/badge/TESTS-8%2F8_PASSING-477DA8?style=for-the-badge)](Python/tests/)

**Live Hosted Dashboard:** https://loan-default-risk-analysis-gxappdauryndmo5aeh6zghr.streamlit.app/  
**Domain:** Banking & Credit Risk Analytics  
**GitHub Repository:** https://github.com/akshita377/Loan-Default-Risk-Analysis  
**Stack:** Python, Streamlit, Plotly, Pandas, NumPy, Oracle 21c XE SQL & PL/SQL, SQLite, Power BI (DAX), Starlette, Unittest

An end-to-end credit risk analytics project and interactive web platform analyzing historical LendingClub loan data (2007–2018 Q4) to evaluate default patterns across loan grades, borrower income, debt-to-income (DTI) ratios, loan purposes, terms, and origination cohorts.

> **Analytical Disclaimer:** This is a **historical descriptive and diagnostic risk-analysis project**, not an approved credit-scoring system or automated underwriting engine. Observational relationships do not prove causation, and post-origination servicing/recovery fields are strictly excluded from pre-loan risk profiling.

---

## Business Problem & Objectives

Financial institutions need consistent, auditable portfolio risk analytics without conflicting KPI definitions across spreadsheets, databases, and BI dashboards. This project:
1. Establishes an auditable Python cleaning and feature-engineering pipeline for LendingClub historical loan records.
2. Implements a normalized **Star Schema** in Oracle Database (`FACT_LOANS` + 6 dimension tables) with PK/FK/CHECK constraints, analytical views, and PL/SQL risk-classification procedures.
3. Enforces a strict **matured-loan default-rate denominator** across Python, Oracle SQL, and Power BI DAX so ongoing/unresolved loans never artificially dilute default rates.
4. Distinguishes **Defaulted Loan Amount** (original principal exposure at origination) from actual net charge-off loss.

---

## Technology Stack

- **Web & Interactive App:** Streamlit Community Cloud (`streamlit_app.py`), Plotly, Starlette REST API (`backend/app.py`), SQLite (`sqlite3`)
- **Python:** Python 3.x, Pandas, NumPy, Matplotlib, Seaborn, Jupyter Notebook, `python-oracledb`, SQLAlchemy, `unittest`/`pytest`
- **Database:** Oracle Database (12c/19c/21c/23ai), Oracle SQL, PL/SQL, Oracle SQL Developer, SQL*Loader
- **Visualization:** Microsoft Power BI Desktop, Power Query (M), DAX, Interactive Slicers, Grade-to-Subgrade Drill-Down
- **Version Control:** Git & GitHub

---

## Dataset Source & Description

- **Source:** [LendingClub Loan Data on Kaggle](https://www.kaggle.com/datasets/wordsforthewise/lending-club)
- **Preferred File:** `accepted_2007_to_2018Q4.csv` (save as `Dataset/raw_data.csv` — see [Dataset/DOWNLOAD_INSTRUCTIONS.md](Dataset/DOWNLOAD_INSTRUCTIONS.md))
- **Grain:** One row per originated loan listing (`loan_id`). Because `member_id` is documented as null in the public Kaggle export, no synthetic borrower IDs or relationships are fabricated.
- **Data Dictionary:** [Dataset/data_dictionary.csv](Dataset/data_dictionary.csv) (automatically updated with actual missing-value percentages upon pipeline execution).

---

## Standardized KPI Definitions

| KPI | Definition / Formula | Governance Notes |
| :--- | :--- | :--- |
| **Total Loans** | `COUNT(loan_id)` | All valid loans in filter context |
| **Total Loan Amount** | `SUM(loan_amount)` | Total original principal originated |
| **Defaulted Loans** | `COUNT(WHERE default_flag = 1)` | `Charged Off`, `Default`, `Does not meet the credit policy. Status:Charged Off` |
| **Fully Paid Loans** | `COUNT(WHERE default_flag = 0)` | `Fully Paid`, `Does not meet the credit policy. Status:Fully Paid` |
| **Matured Loans** | `Defaulted Loans + Fully Paid Loans` | Excludes `Current`, `In Grace Period`, `Late`, `Issued` (`default_flag IS NULL`) |
| **Default Rate (%)** | `(Defaulted Loans / Matured Loans) * 100` | Terminal default rate over matured loans only |
| **Fully Paid Rate (%)** | `(Fully Paid Loans / Matured Loans) * 100` | Terminal repayment rate over matured loans only |
| **Defaulted Loan Amount** | `SUM(loan_amount WHERE default_flag = 1)` | Original principal exposure (not net loss) |
| **Average Loan Amount** | `SUM(loan_amount) / COUNT(loan_id)` | Mean original loan size |
| **Average Interest Rate (%)** | `AVG(interest_rate)` | Unweighted mean contractual rate |
| **Weighted Avg Interest Rate** | `SUM(interest_rate * loan_amount) / SUM(loan_amount)` | Principal-weighted coupon rate |
| **Average Annual Income** | `AVG(annual_income WHERE annual_income > 0)` | Mean gross borrower income |
| **Average DTI Ratio** | `AVG(dti WHERE dti >= 0)` | Mean debt-to-income ratio |

---

## Database Star Schema

- **Star Schema Diagram:** [Documentation/Star_Schema.png](Documentation/Star_Schema.png)
- **ER Diagram:** [Documentation/ER_Diagram.png](Documentation/ER_Diagram.png)
- **Fact Table:** `FACT_LOANS` (`loan_id` PK, 6 dimension FKs, origination financial metrics, engineered risk bands, `risk_category`, `default_flag`)
- **Dimension Tables:** `DIM_DATE`, `DIM_GRADE`, `DIM_PURPOSE`, `DIM_EMPLOYMENT`, `DIM_LOAN_STATUS`, `DIM_HOME_OWNERSHIP`
- **Governance Tables:** `RISK_THRESHOLD_CONFIG`, `ETL_LOAD_LOG`

---

## Repository Structure

```text
Loan-Default-Risk-Analysis/
├── Dataset/
│   ├── DOWNLOAD_INSTRUCTIONS.md
│   ├── data_dictionary.csv
│   └── star_schema/                  # Generated by Python/run_pipeline.py
├── Python/
│   ├── loan_analytics.py             # Reusable cleaning, KPI, risk, & Star Schema module
│   ├── pdf_reporter.py               # Vector PDF report generator
│   ├── run_pipeline.py               # End-to-end CLI pipeline runner
│   ├── load_to_oracle.py             # python-oracledb batch loader (uses env vars)
│   ├── data_exploration.ipynb        # EDA & missingness audit notebook
│   ├── data_cleaning.ipynb           # Audited cleaning & feature engineering notebook
│   ├── data_quality_report.ipynb     # Validation & PDF report generation notebook
│   ├── requirements.txt
│   └── tests/test_loan_analytics.py
├── Oracle_SQL/
│   ├── 01_create_tables.sql
│   ├── 02_create_sequences.sql
│   ├── 03_load_data.sql
│   ├── 04_data_validation.sql
│   ├── 05_analysis_queries.sql
│   ├── 06_create_views.sql
│   ├── 07_risk_classification.sql
│   ├── 08_plsql_procedures.sql
│   ├── load_via_sqlldr.ps1
│   └── sqlldr/                       # SQL*Loader control files
├── PowerBI/
│   ├── DAX_Measures.md
│   ├── Dashboard_Guide.md
│   └── README_PBIX_STATUS.md
├── Documentation/
│   ├── Problem_Statement.pdf
│   ├── ER_Diagram.png
│   ├── Star_Schema.png
│   ├── Data_Quality_Report.pdf
│   ├── Insights_Summary.pdf
│   ├── Data_Quality_Framework.md
│   ├── Insights_Framework.md
│   └── Testing_Report.md
├── Screenshots/
│   └── README.md
├── Demo/
│   ├── Demo_Script.md
│   └── demo_video_link.txt
├── backend/
│   ├── app.py                        # Local Starlette REST API + SQLite server
│   └── db_builder.py                 # SQLite warehouse builder & CSV normalizer
├── streamlit_app.py                  # Deployed Streamlit Community Cloud web app
├── index.html                        # Local interactive dashboard frontend
├── requirements.txt                  # Cloud & web app Python dependencies
├── start_localhost.bat               # One-click local backend launcher (port 8000)
├── run_setup.bat
├── run_setup.ps1
├── README.md
└── .gitignore
```

---

## Execution Instructions

### 0. Live Web Dashboard (Streamlit Cloud & Local)
- **Live Cloud URL:** Open https://loan-default-risk-analysis-gxappdauryndmo5aeh6zghr.streamlit.app/ directly in any browser (auto-loads `Dataset/sample_loans.csv` and supports live CSV uploads + SQLite queries).
- **Run Streamlit Locally:**
  ```bash
  pip install -r requirements.txt
  streamlit run streamlit_app.py
  ```
- **Run Local REST Backend (`http://localhost:8000`):** Double-click `start_localhost.bat` or run `python backend/app.py`.

### 1. Python Setup & Pipeline Execution
1. Download `accepted_2007_to_2018Q4.csv` from Kaggle and place it at `Dataset/raw_data.csv` (see [Dataset/DOWNLOAD_INSTRUCTIONS.md](Dataset/DOWNLOAD_INSTRUCTIONS.md)).
2. Install Python dependencies:
   ```bash
   pip install -r Python/requirements.txt
   ```
3. Run unit tests:
   ```bash
   python -m unittest discover -s Python/tests -v
   ```
4. Execute the end-to-end pipeline (or run `run_setup.bat`):
   ```bash
   python Python/run_pipeline.py
   ```
   This produces `Dataset/cleaned_data.csv`, `Dataset/star_schema/*.csv`, `Documentation/Data_Quality_Report.pdf`, `Documentation/Insights_Summary.pdf`, and `Documentation/python_reconciliation_metrics.json`.

### 2. Oracle Database Execution
1. Execute DDL and sequence scripts in SQL Developer:
   - `Oracle_SQL/01_create_tables.sql`
   - `Oracle_SQL/02_create_sequences.sql`
2. Load data using **Oracle SQL*Loader** (`Oracle_SQL/load_via_sqlldr.ps1`) or `Python/load_to_oracle.py` (with `ORACLE_USER`, `ORACLE_PASSWORD`, `ORACLE_DSN` env vars), or SQL Developer Import Wizard + `Oracle_SQL/03_load_data.sql`.
3. Validate, analyze, and run PL/SQL procedures:
   - `Oracle_SQL/04_data_validation.sql`
   - `Oracle_SQL/05_analysis_queries.sql`
   - `Oracle_SQL/06_create_views.sql`
   - `Oracle_SQL/07_risk_classification.sql`
   - `Oracle_SQL/08_plsql_procedures.sql`

### 3. Power BI Dashboard Setup
Follow [PowerBI/Dashboard_Guide.md](PowerBI/Dashboard_Guide.md) and [PowerBI/DAX_Measures.md](PowerBI/DAX_Measures.md) to connect Power BI Desktop to your Oracle Star Schema, build the 3 dashboard pages (`Executive Overview`, `Borrower Risk Analysis`, `Loan Grade and Portfolio Risk`), reconcile KPIs against `Oracle_SQL/04_data_validation.sql`, and export screenshots into `Screenshots/`.

---

## Key Findings (Observed LendingClub 2007–2018 Q4)

- **Portfolio Overview:** `2,260,668` valid loans (`1,348,099` matured: `269,360` defaulted, `1,078,739` fully paid; `912,569` ongoing/unresolved); matured default rate = **19.98%**, total principal = **\$34.02B**, defaulted original principal exposure = **\$4.19B** (100% reconciled between Python and Oracle 21c XE).
- **Grade Gradient:** Observed default rates range from **6.04%** (Grade A) and **13.40%** (Grade B) up to **22.44%** (C), **30.38%** (D), **38.43%** (E), **45.15%** (F), and **49.67%** (G).
- **Term, DTI & Income:** 60-month loans show **32.45%** observed default vs. **16.02%** for 36-month loans; Very High DTI (`30%+`) shows **29.17%** vs. **14.93%** for Low DTI (`< 10%`); `< $40K` income records **23.77%** vs. **14.95%** for `$150K+`.

---

## Limitations & Future Improvements

- **Limitations:** Historical observational patterns do not imply causation; recent 2017–2018 origination cohorts exhibit right-censoring (higher proportion of `Current` loans); `Defaulted Loan Amount` reflects original principal rather than net charge-off loss; small segments require minimum sample-size filtering.
- **Future Improvements:** Add a calibrated, chronologically split (`issue_d`) predictive extension, incorporate net recovery loss (`total_rec_prncp`, `recoveries`) strictly for post-default loss-given-default (LGD) reporting, and publish automated Power BI scheduled refresh.

---

## Author / Contributor

- **Author:** `[Akshita Agarwal/ Your Name]`
- **Role:** Data Analyst / BI Developer
- **GitHub:** https://github.com/akshita377/Loan-Default-Risk-Analysis
- **Live Website:** https://loan-default-risk-analysis-gxappdauryndmo5aeh6zghr.streamlit.app/
