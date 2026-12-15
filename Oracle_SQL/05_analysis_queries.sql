-- ============================================================================
-- 05_analysis_queries.sql
-- Purpose: 15 standardized analytical queries answering all business questions.
-- KPI Governance:
--   - Matured Loans = COUNT(CASE WHEN default_flag IN (0, 1) THEN 1 END)
--   - Default Rate (%) = Defaulted Loans / Matured Loans * 100
--   - Ongoing/unresolved loans (default_flag IS NULL) are EXCLUDED from the
--     default-rate denominator, while still included in Total Loans / Total Loan Amount.
--   - Defaulted Loan Amount = Original principal exposure (not net charge-off loss).
-- ============================================================================

-- Q1. Overall Loan Portfolio Statistics (All 13 KPIs)
SELECT
    COUNT(*) AS total_loans,
    ROUND(SUM(loan_amount), 2) AS total_loan_amount,
    SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    SUM(CASE WHEN default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
    SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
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

-- Q2. Default Rate by Loan Grade
SELECT
    g.grade,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    SUM(CASE WHEN f.default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
JOIN DIM_GRADE g ON f.grade_key = g.grade_key
GROUP BY g.grade, g.grade_order
ORDER BY g.grade_order;

-- Q3. Default Rate by Subgrade
SELECT
    g.grade,
    g.sub_grade,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct
FROM FACT_LOANS f
JOIN DIM_GRADE g ON f.grade_key = g.grade_key
GROUP BY g.grade, g.sub_grade, g.sub_grade_order
ORDER BY g.sub_grade_order;

-- Q4. Default Rate by Annual Income Category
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
    ROUND(AVG(f.dti), 2) AS avg_dti_pct
FROM FACT_LOANS f
GROUP BY f.income_category
ORDER BY
    (CASE f.income_category
        WHEN '< $40K' THEN 1
        WHEN '$40K - $69.9K' THEN 2
        WHEN '$70K - $99.9K' THEN 3
        WHEN '$100K - $149.9K' THEN 4
        WHEN '$150K+' THEN 5
        ELSE 6
    END) ASC;

-- Q5. Default Rate by Loan Purpose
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
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
JOIN DIM_PURPOSE p ON f.purpose_key = p.purpose_key
GROUP BY p.purpose, p.purpose_group
ORDER BY default_rate_pct DESC NULLS LAST;

-- Q6. Default Rate by Employment Length
SELECT
    e.employment_length,
    e.emp_length_category,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct
FROM FACT_LOANS f
JOIN DIM_EMPLOYMENT e ON f.employment_key = e.employment_key
GROUP BY e.employment_length, e.emp_length_category, e.emp_length_years
ORDER BY e.emp_length_years NULLS LAST;

-- Q7. Default Rate by DTI Category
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
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct
FROM FACT_LOANS f
GROUP BY f.dti_category
ORDER BY
    (CASE f.dti_category
        WHEN 'Low (< 10%)' THEN 1
        WHEN 'Moderate (10% - 19.99%)' THEN 2
        WHEN 'High (20% - 29.99%)' THEN 3
        WHEN 'Very High (30%+)' THEN 4
        ELSE 5
    END) ASC;

-- Q8. Default Rate by Loan Term
SELECT
    f.term_months,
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
GROUP BY f.term_months
ORDER BY f.term_months;

-- Q9. Default Rate by Interest Rate Category
SELECT
    f.interest_rate_category,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
GROUP BY f.interest_rate_category
ORDER BY
    (CASE f.interest_rate_category
        WHEN 'Low (< 10%)' THEN 1
        WHEN 'Moderate (10% - 14.99%)' THEN 2
        WHEN 'Elevated (15% - 19.99%)' THEN 3
        WHEN 'High (20%+)' THEN 4
        ELSE 5
    END) ASC;

-- Q10. Yearly Loan Issuance Trends
SELECT
    d.issue_year,
    COUNT(*) AS total_loans,
    ROUND(SUM(f.loan_amount), 2) AS total_loan_amount,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct
FROM FACT_LOANS f
JOIN DIM_DATE d ON f.issue_date_key = d.date_key
GROUP BY d.issue_year
ORDER BY d.issue_year;

-- Q11. Monthly Loan Issuance Trends
SELECT
    d.year_month,
    d.issue_year,
    d.issue_month,
    COUNT(*) AS total_loans,
    ROUND(SUM(f.loan_amount), 2) AS total_loan_amount,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct
FROM FACT_LOANS f
JOIN DIM_DATE d ON f.issue_date_key = d.date_key
GROUP BY d.year_month, d.issue_year, d.issue_month
ORDER BY d.issue_year, d.issue_month;

-- Q12. Defaulted Loan Amount (Original Principal Exposure) by Grade
SELECT
    g.grade,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END) * 100.0
        / NULLIF(SUM(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END)) OVER (), 0),
        2
    ) AS share_of_total_defaulted_amt_pct
FROM FACT_LOANS f
JOIN DIM_GRADE g ON f.grade_key = g.grade_key
GROUP BY g.grade, g.grade_order
ORDER BY g.grade_order;

-- Q13. Fully Paid vs Defaulted (and Ongoing) Loan Distribution
SELECT
    s.status_category,
    COUNT(*) AS loan_count,
    ROUND(COUNT(*) * 100.0 / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS pct_of_portfolio,
    ROUND(SUM(f.loan_amount), 2) AS total_principal_amount,
    ROUND(AVG(f.interest_rate), 2) AS avg_interest_rate_pct
FROM FACT_LOANS f
JOIN DIM_LOAN_STATUS s ON f.loan_status_key = s.loan_status_key
GROUP BY s.status_category
ORDER BY loan_count DESC;

-- Q14. High-Risk Loan Categories (Risk Category x Term)
SELECT
    f.risk_category,
    f.term_months,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS default_rate_pct,
    ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
FROM FACT_LOANS f
GROUP BY f.risk_category, f.term_months
ORDER BY default_rate_pct DESC NULLS LAST;

-- Q15. Top Five Loan Purposes by Default Rate (Minimum Sample Size >= 100 Matured Loans)
SELECT *
FROM (
    SELECT
        p.purpose,
        COUNT(*) AS total_loans,
        SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
        ROUND(
            SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
            / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
            2
        ) AS default_rate_pct,
        ROUND(SUM(CASE WHEN f.default_flag = 1 THEN f.loan_amount ELSE 0 END), 2) AS defaulted_loan_amount
    FROM FACT_LOANS f
    JOIN DIM_PURPOSE p ON f.purpose_key = p.purpose_key
    GROUP BY p.purpose
    HAVING SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) >= 100
    ORDER BY default_rate_pct DESC
)
FETCH FIRST 5 ROWS ONLY;

