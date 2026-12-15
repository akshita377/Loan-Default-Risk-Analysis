-- ============================================================================
-- 06_create_views.sql
-- Purpose: Reusable Oracle analytical views consumed by BI tools and analysts.
-- ============================================================================

CREATE OR REPLACE VIEW VW_LOAN_OVERVIEW AS
SELECT
    COUNT(*) AS total_loans,
    ROUND(SUM(loan_amount), 2) AS total_loan_amount,
    SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    SUM(CASE WHEN default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
    SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN default_flag IS NULL THEN 1 ELSE 0 END) AS ongoing_unresolved_loans,
    ROUND(
        SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(
        SUM(CASE WHEN default_flag = 0 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS fully_paid_rate_pct,
    ROUND(AVG(loan_amount), 2) AS avg_loan_amount,
    ROUND(AVG(interest_rate), 2) AS avg_interest_rate_pct,
    ROUND(SUM(CASE WHEN default_flag = 1 THEN loan_amount ELSE 0 END), 2) AS defaulted_loan_amount,
    ROUND(AVG(CASE WHEN annual_income > 0 THEN annual_income END), 2) AS avg_annual_income,
    ROUND(AVG(CASE WHEN dti >= 0 THEN dti END), 2) AS avg_dti_pct,
    ROUND(SUM(interest_rate * loan_amount) / NULLIF(SUM(loan_amount), 0), 2) AS weighted_avg_interest_rate_pct
FROM FACT_LOANS;

CREATE OR REPLACE VIEW VW_DEFAULT_BY_GRADE AS
SELECT
    g.grade,
    g.sub_grade,
    g.grade_order,
    g.sub_grade_order,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    SUM(CASE WHEN f.default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.loan_amount), 2) AS avg_loan_amount,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
JOIN DIM_GRADE g ON f.grade_key = g.grade_key
GROUP BY g.grade, g.sub_grade, g.grade_order, g.sub_grade_order;

CREATE OR REPLACE VIEW VW_DEFAULT_BY_PURPOSE AS
SELECT
    p.purpose,
    p.purpose_group,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(SUM(f.loan_amount), 2) AS total_loan_amount,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct
FROM FACT_LOANS f
JOIN DIM_PURPOSE p ON f.purpose_key = p.purpose_key
GROUP BY p.purpose, p.purpose_group;

CREATE OR REPLACE VIEW VW_DEFAULT_BY_INCOME AS
SELECT
    f.income_category,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.loan_amount), 2) AS avg_loan_amount,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct,
    ROUND(AVG(f.dti), 2) AS avg_dti_pct
FROM FACT_LOANS f
GROUP BY f.income_category;

CREATE OR REPLACE VIEW VW_DEFAULT_BY_DTI AS
SELECT
    f.dti_category,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.loan_amount), 2) AS avg_loan_amount,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct
FROM FACT_LOANS f
GROUP BY f.dti_category;

CREATE OR REPLACE VIEW VW_MONTHLY_LOAN_TRENDS AS
SELECT
    d.date_key,
    d.full_date,
    d.issue_year,
    d.issue_quarter,
    d.issue_month,
    d.year_month,
    COUNT(*) AS total_loans,
    ROUND(SUM(f.loan_amount), 2) AS total_loan_amount,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
JOIN DIM_DATE d ON f.issue_date_key = d.date_key
GROUP BY d.date_key, d.full_date, d.issue_year, d.issue_quarter, d.issue_month, d.year_month;

CREATE OR REPLACE VIEW VW_RISK_DISTRIBUTION AS
SELECT
    f.risk_category,
    COUNT(*) AS total_loans,
    ROUND(COUNT(*) * 100.0 / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS portfolio_share_pct,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.loan_amount), 2) AS avg_loan_amount,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
GROUP BY f.risk_category;

