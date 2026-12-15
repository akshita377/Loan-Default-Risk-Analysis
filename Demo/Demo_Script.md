# 5–8 Minute Project Demonstration Script

**Title:** Loan Default Risk Analysis Using Python, Oracle SQL, and Power BI  
**Target Duration:** 6–7 minutes  
**Note:** Record this walkthrough after placing `Dataset/raw_data.csv`, running the Python & Oracle pipelines, and building `PowerBI/Loan_Default_Dashboard.pbix`.

---

## 1. Project Introduction (0:00 – 0:35)
- **Visual:** Repository root (`README.md`) and architecture diagram.
- **Narration:**
  > "Hello everyone. Today I'm presenting an end-to-end credit risk analytics project: *Loan Default Risk Analysis Using Python, Oracle SQL, and Power BI*. In this project, I act as a Data Analyst for a consumer lending institution, analyzing historical LendingClub loan data from 2007 to 2018 Q4 to identify default patterns, quantify defaulted principal exposure, and deliver executive-ready BI reporting."

## 2. Business Problem & KPI Governance (0:35 – 1:15)
- **Visual:** `Documentation/Problem_Statement.pdf`.
- **Narration:**
  > "Lending portfolios often suffer from inconsistent default metrics—especially when active or current loans are mistakenly included in the default-rate denominator, or when original defaulted principal is confused with actual net loss. To prevent that, we standardized 13 KPIs across Python, Oracle SQL, and Power BI. Crucially, `Default Rate` is strictly calculated over **matured loans only** (`Charged Off` / `Default` divided by `Defaulted + Fully Paid`), excluding ongoing or unresolved loans from the denominator. This is a historical diagnostic study—not an automated credit-scoring model—and we explicitly avoid post-origination data leakage."

## 3. Dataset Overview & Data Dictionary (1:15 – 1:50)
- **Visual:** `Dataset/data_dictionary.csv` and `Python/data_exploration.ipynb`.
- **Narration:**
  > "Our dataset is the LendingClub `accepted_2007_to_2018Q4.csv` dataset. Each row represents one originated loan listing identified by `loan_id`. Notice that `member_id` is null in the public export, so we never invent artificial borrower IDs. In `data_dictionary.csv`, every column is documented with its business meaning, missing-value percentage, and whether it is safe for pre-loan risk analysis—strictly flagging post-origination fields like `recoveries`, `total_pymnt`, and `last_fico_range_high` as leakage."

## 4. Python Data-Cleaning & Quality Validation (1:50 – 2:45)
- **Visual:** `Python/data_cleaning.ipynb`, `Python/loan_analytics.py`, and `Documentation/Data_Quality_Report.pdf`.
- **Narration:**
  > "In Python, `loan_analytics.py` implements modular, auditable cleaning. We remove non-loan footer rows, deduplicate on `loan_id`, parse percentages and dates, validate positive loan amounts and interest rates, and sanitize impossible negative incomes or DTIs without blindly deleting legitimate high-income outliers. We map `loan_status` to `default_flag` (`1` defaulted, `0` fully paid, `NULL` ongoing), engineer origination-time bands for income, DTI, interest rate, loan age, and employment tenure, and export both `cleaned_data.csv` and Star Schema CSVs alongside an automated `Data_Quality_Report.pdf`."

## 5. Oracle Database Star Schema (2:45 – 3:30)
- **Visual:** `Documentation/Star_Schema.png`, `Documentation/ER_Diagram.png`, and `Oracle_SQL/01_create_tables.sql`.
- **Narration:**
  > "Next, we load the data into an Oracle Star Schema warehouse. `FACT_LOANS` sits at the center at `loan_id` grain, linked via enforced primary and foreign keys to six dimensions: `DIM_DATE`, `DIM_GRADE`, `DIM_PURPOSE`, `DIM_EMPLOYMENT`, `DIM_LOAN_STATUS`, and `DIM_HOME_OWNERSHIP`, plus `RISK_THRESHOLD_CONFIG` and `ETL_LOAD_LOG`. All analytical columns carry `CHECK` constraints and B-tree indexes."

## 6. Oracle SQL Analytical Queries & Views (3:30 – 4:15)
- **Visual:** SQL Developer showing `Oracle_SQL/05_analysis_queries.sql` and `06_create_views.sql`.
- **Narration:**
  > "Using `05_analysis_queries.sql` and seven reusable views in `06_create_views.sql`, we evaluate default rates by grade, subgrade, income tier, DTI band, loan purpose, employment length, loan term, and monthly cohorts. For purpose comparisons, we apply a minimum sample-size threshold (`Matured Loans >= 100`) so small segments don't distort rankings."

## 7. PL/SQL Risk Classification & Auditing (4:15 – 4:50)
- **Visual:** `Oracle_SQL/07_risk_classification.sql` and `08_plsql_procedures.sql`.
- **Narration:**
  > "Our `PKG_LOAN_RISK_ANALYTICS` PL/SQL package automates three operational tasks: `PR_VALIDATE_LOAN_RECORDS` verifies flag and range integrity, `PR_RECALCULATE_RISK_CATEGORIES` classifies loans into Low, Medium, and High Risk dynamically from observed grade default rates and `RISK_THRESHOLD_CONFIG`, and `PR_GENERATE_RISK_SUMMARY` outputs an audited summary logged to `ETL_LOAD_LOG`."

## 8. Power BI Dashboard Demonstration (4:50 – 5:55)
- **Visual:** `PowerBI/Loan_Default_Dashboard.pbix` (Pages 1, 2, and 3).
- **Narration:**
  > "Power BI connects to our Oracle Star Schema with single-direction `1:*` relationships and standardized DAX measures. On **Page 1 (Executive Overview)**, we see the six headline KPI cards, monthly issuance trends, default rate by grade, and portfolio mix with interactive slicers. Switching to **Page 2 (Borrower Risk Analysis)**, we slice default rates by income, employment length, DTI, and home ownership. Finally, on **Page 3 (Loan Grade & Portfolio Risk)**, we use the Grade-to-Subgrade drill-down hierarchy to inspect granular `A1` through `G5` risk and principal exposure."

## 9. Key Business Insights & Reconciliation (5:55 – 6:30)
- **Visual:** `Documentation/Insights_Summary.pdf` and `Documentation/Testing_Report.md`.
- **Narration:**
  > "Every metric across Python, Oracle SQL, and Power BI reconciles exactly under identical matured-loan denominators. Our `Insights_Summary.pdf` translates observed patterns—across credit grades, DTI leverage, loan terms, and borrowing purposes—into concrete credit-policy and risk-monitoring recommendations while clearly noting right-censoring and correlation boundaries."

## 10. Final Conclusion (6:30 – 7:00)
- **Visual:** GitHub Repository overview.
- **Narration:**
  > "To wrap up, this project demonstrates an end-to-end, reproducible credit analytics architecture combining Python engineering, Oracle SQL/PLSQL warehousing, and Power BI decision support. Thank you for watching!"

