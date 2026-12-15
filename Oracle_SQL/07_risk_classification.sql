-- ============================================================================
-- 07_risk_classification.sql
-- Purpose: Define Risk Classification thresholds (Low / Medium / High Risk),
--          document threshold methodology, and verify risk tier metrics.
--
-- Methodology:
--   Risk categories are derived from observed historical default rates across
--   sufficiently large, comparable matured-loan grade cohorts (min N >= 30):
--     - Low Risk:    Observed Default Rate <  12.00%
--     - Medium Risk: Observed Default Rate >= 12.00% and < 22.00%
--     - High Risk:   Observed Default Rate >= 22.00%
-- ============================================================================

-- 1. Seed / Update RISK_THRESHOLD_CONFIG
MERGE INTO RISK_THRESHOLD_CONFIG tgt
USING (
    SELECT 'Low Risk' AS risk_category, 0.00 AS min_default_rate_pct, 11.99 AS max_default_rate_pct,
           'Observed matured-loan grade default rate below 12.00% (typically prime Grades A-B).' AS methodology_note
    FROM DUAL
    UNION ALL
    SELECT 'Medium Risk', 12.00, 21.99,
           'Observed matured-loan grade default rate between 12.00% and 21.99% (typically Grades C-D).'
    FROM DUAL
    UNION ALL
    SELECT 'High Risk', 22.00, 100.00,
           'Observed matured-loan grade default rate at or above 22.00% (typically Grades E-G).'
    FROM DUAL
) src
ON (tgt.risk_category = src.risk_category)
WHEN MATCHED THEN
    UPDATE SET
        tgt.min_default_rate_pct = src.min_default_rate_pct,
        tgt.max_default_rate_pct = src.max_default_rate_pct,
        tgt.methodology_note     = src.methodology_note,
        tgt.updated_at           = SYSTIMESTAMP
WHEN NOT MATCHED THEN
    INSERT (risk_category, min_default_rate_pct, max_default_rate_pct, methodology_note)
    VALUES (src.risk_category, src.min_default_rate_pct, src.max_default_rate_pct, src.methodology_note);

COMMIT;

-- 2. Grade-level calibration view against thresholds
SELECT
    g.grade,
    COUNT(*) AS total_loans,
    SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
    ROUND(
        SUM(CASE WHEN f.default_flag = 1 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN f.default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
        2
    ) AS observed_default_rate_pct,
    MAX(f.risk_category) AS assigned_risk_category
FROM FACT_LOANS f
JOIN DIM_GRADE g ON f.grade_key = g.grade_key
GROUP BY g.grade, g.grade_order
ORDER BY g.grade_order;

-- 3. Portfolio summary by Risk Category
SELECT
    risk_category,
    total_loans,
    portfolio_share_pct,
    matured_loans,
    defaulted_loans,
    default_rate_pct,
    avg_loan_amount,
    avg_interest_rate_pct,
    defaulted_loan_amount
FROM VW_RISK_DISTRIBUTION
ORDER BY
    (CASE risk_category
        WHEN 'Low Risk' THEN 1
        WHEN 'Medium Risk' THEN 2
        WHEN 'High Risk' THEN 3
        ELSE 4
    END) ASC;

