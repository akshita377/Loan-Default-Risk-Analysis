-- ============================================================================
-- 04_data_validation.sql
-- Purpose: Post-load data integrity, constraint, status-mapping, and
--          cross-platform reconciliation checks in Oracle SQL.
-- ============================================================================

-- 1. Row counts across all Star Schema tables
SELECT 'DIM_DATE' AS table_name, COUNT(*) AS row_count FROM DIM_DATE
UNION ALL
SELECT 'DIM_GRADE', COUNT(*) FROM DIM_GRADE
UNION ALL
SELECT 'DIM_PURPOSE', COUNT(*) FROM DIM_PURPOSE
UNION ALL
SELECT 'DIM_EMPLOYMENT', COUNT(*) FROM DIM_EMPLOYMENT
UNION ALL
SELECT 'DIM_LOAN_STATUS', COUNT(*) FROM DIM_LOAN_STATUS
UNION ALL
SELECT 'DIM_HOME_OWNERSHIP', COUNT(*) FROM DIM_HOME_OWNERSHIP
UNION ALL
SELECT 'FACT_LOANS', COUNT(*) FROM FACT_LOANS;

-- 2. Verify no duplicate loan_id in FACT_LOANS
SELECT COUNT(*) AS duplicate_loan_id_groups
FROM (
    SELECT loan_id
    FROM FACT_LOANS
    GROUP BY loan_id
    HAVING COUNT(*) > 1
);

-- 3. Verify FACT_LOANS.default_flag matches DIM_LOAN_STATUS.default_flag
SELECT COUNT(*) AS mismatched_target_flag_rows
FROM FACT_LOANS f
JOIN DIM_LOAN_STATUS s ON f.loan_status_key = s.loan_status_key
WHERE NVL(f.default_flag, -1) <> NVL(s.default_flag, -1);

-- 4. Check for anomalous financial or rate values
SELECT
    SUM(CASE WHEN loan_amount <= 0 OR loan_amount IS NULL THEN 1 ELSE 0 END) AS invalid_loan_amount,
    SUM(CASE WHEN interest_rate <= 0 OR interest_rate > 100 OR interest_rate IS NULL THEN 1 ELSE 0 END) AS invalid_interest_rate,
    SUM(CASE WHEN annual_income < 0 THEN 1 ELSE 0 END) AS negative_annual_income,
    SUM(CASE WHEN dti < 0 THEN 1 ELSE 0 END) AS negative_dti,
    SUM(CASE WHEN risk_category NOT IN ('Low Risk', 'Medium Risk', 'High Risk') THEN 1 ELSE 0 END) AS invalid_risk_category
FROM FACT_LOANS;

-- 5. Target breakdown by status_category (confirm ongoing loans have NULL default_flag)
SELECT
    s.status_category,
    s.loan_status,
    s.default_flag,
    COUNT(*) AS loan_count,
    ROUND(SUM(f.loan_amount), 2) AS total_loan_amount
FROM FACT_LOANS f
JOIN DIM_LOAN_STATUS s ON f.loan_status_key = s.loan_status_key
GROUP BY s.status_category, s.loan_status, s.default_flag
ORDER BY s.status_category, loan_count DESC;

-- 6. Cross-Platform Reconciliation Snapshot (Compare with Python & Power BI)
SELECT
    COUNT(*) AS total_loans,
    ROUND(SUM(loan_amount), 2) AS total_loan_amount,
    SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    SUM(CASE WHEN default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
    SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN default_flag IS NULL THEN 1 ELSE 0 END) AS unresolved_loans,
    ROUND(
        SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        4
    ) AS default_rate_pct,
    ROUND(SUM(CASE WHEN default_flag = 1 THEN loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS;

