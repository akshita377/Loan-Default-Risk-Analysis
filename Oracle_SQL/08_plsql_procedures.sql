-- ============================================================================
-- 08_plsql_procedures.sql
-- Purpose: Production-grade PL/SQL package for:
--   1. Validating loaded FACT_LOANS records (PR_VALIDATE_LOAN_RECORDS)
--   2. Recalculating risk categories dynamically from observed matured default
--      rates and RISK_THRESHOLD_CONFIG (PR_RECALCULATE_RISK_CATEGORIES)
--   3. Generating formatted portfolio risk summaries (PR_GENERATE_RISK_SUMMARY)
-- ============================================================================

CREATE OR REPLACE PACKAGE PKG_LOAN_RISK_ANALYTICS AS
    -- Validate FACT_LOANS integrity and log summary counts
    PROCEDURE PR_VALIDATE_LOAN_RECORDS(
        p_invalid_count OUT NUMBER
    );

    -- Recalculate FACT_LOANS.risk_category based on observed grade default rates
    PROCEDURE PR_RECALCULATE_RISK_CATEGORIES(
        p_min_sample_size IN NUMBER DEFAULT 30,
        p_rows_updated    OUT NUMBER
    );

    -- Print portfolio KPIs and risk-tier summary via DBMS_OUTPUT
    PROCEDURE PR_GENERATE_RISK_SUMMARY;
END PKG_LOAN_RISK_ANALYTICS;
/

CREATE OR REPLACE PACKAGE BODY PKG_LOAN_RISK_ANALYTICS AS

    PROCEDURE log_event(
        p_proc_name IN VARCHAR2,
        p_status    IN VARCHAR2,
        p_rows      IN NUMBER,
        p_msg       IN VARCHAR2
    ) IS
        PRAGMA AUTONOMOUS_TRANSACTION;
    BEGIN
        INSERT INTO ETL_LOAD_LOG (log_id, procedure_name, execution_status, records_processed, message)
        VALUES (SEQ_LOAD_LOG_ID.NEXTVAL, p_proc_name, p_status, p_rows, SUBSTR(p_msg, 1, 500));
        COMMIT;
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK;
    END log_event;

    PROCEDURE PR_VALIDATE_LOAN_RECORDS(
        p_invalid_count OUT NUMBER
    ) IS
        v_total_rows      NUMBER := 0;
        v_flag_mismatch   NUMBER := 0;
        v_range_issues    NUMBER := 0;
    BEGIN
        SELECT COUNT(*) INTO v_total_rows FROM FACT_LOANS;

        -- Check consistency between FACT_LOANS.default_flag and DIM_LOAN_STATUS.default_flag
        SELECT COUNT(*)
        INTO v_flag_mismatch
        FROM FACT_LOANS f
        JOIN DIM_LOAN_STATUS s ON f.loan_status_key = s.loan_status_key
        WHERE NVL(f.default_flag, -1) <> NVL(s.default_flag, -1);

        -- Check numeric sanity
        SELECT COUNT(*)
        INTO v_range_issues
        FROM FACT_LOANS
        WHERE loan_amount <= 0
           OR interest_rate <= 0
           OR interest_rate > 100
           OR (annual_income IS NOT NULL AND annual_income < 0)
           OR (dti IS NOT NULL AND dti < 0);

        p_invalid_count := v_flag_mismatch + v_range_issues;

        log_event(
            'PR_VALIDATE_LOAN_RECORDS',
            CASE WHEN p_invalid_count = 0 THEN 'SUCCESS' ELSE 'WARNING' END,
            v_total_rows,
            'Flag mismatches=' || v_flag_mismatch || ', Range issues=' || v_range_issues
        );
    EXCEPTION
        WHEN OTHERS THEN
            log_event('PR_VALIDATE_LOAN_RECORDS', 'FAILED', 0, SQLERRM);
            RAISE;
    END PR_VALIDATE_LOAN_RECORDS;

    PROCEDURE PR_RECALCULATE_RISK_CATEGORIES(
        p_min_sample_size IN NUMBER DEFAULT 30,
        p_rows_updated    OUT NUMBER
    ) IS
        v_low_max    NUMBER(5,2);
        v_med_max    NUMBER(5,2);
    BEGIN
        SELECT max_default_rate_pct INTO v_low_max
        FROM RISK_THRESHOLD_CONFIG
        WHERE risk_category = 'Low Risk';

        SELECT max_default_rate_pct INTO v_med_max
        FROM RISK_THRESHOLD_CONFIG
        WHERE risk_category = 'Medium Risk';

        -- Update FACT_LOANS.risk_category by matching each loan's grade against
        -- observed matured-loan default rates per grade (falling back to grade tier if sample < p_min_sample_size).
        MERGE INTO FACT_LOANS f
        USING (
            WITH grade_rates AS (
                SELECT
                    g2.grade,
                    SUM(CASE WHEN fl.default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_n,
                    SUM(CASE WHEN fl.default_flag = 1 THEN 1 ELSE 0 END) AS default_n
                FROM DIM_GRADE g2
                LEFT JOIN FACT_LOANS fl ON fl.grade_key = g2.grade_key
                GROUP BY g2.grade
            )
            SELECT
                g.grade_key,
                CASE
                    WHEN gr.matured_n >= p_min_sample_size THEN
                        CASE
                            WHEN (gr.default_n * 100.0 / NULLIF(gr.matured_n, 0)) <= v_low_max
                                THEN 'Low Risk'
                            WHEN (gr.default_n * 100.0 / NULLIF(gr.matured_n, 0)) <= v_med_max
                                THEN 'Medium Risk'
                            ELSE 'High Risk'
                        END
                    ELSE
                        CASE
                            WHEN g.grade IN ('A', 'B') THEN 'Low Risk'
                            WHEN g.grade IN ('C', 'D') THEN 'Medium Risk'
                            ELSE 'High Risk'
                        END
                END AS computed_risk_category
            FROM DIM_GRADE g
            JOIN grade_rates gr ON g.grade = gr.grade
        ) calc
        ON (f.grade_key = calc.grade_key)
        WHEN MATCHED THEN
            UPDATE SET f.risk_category = calc.computed_risk_category
            WHERE f.risk_category <> calc.computed_risk_category;

        p_rows_updated := SQL%ROWCOUNT;
        COMMIT;

        log_event(
            'PR_RECALCULATE_RISK_CATEGORIES',
            'SUCCESS',
            p_rows_updated,
            'Updated risk_category using min_sample_size=' || p_min_sample_size
        );
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            ROLLBACK;
            log_event('PR_RECALCULATE_RISK_CATEGORIES', 'FAILED', 0, 'Missing RISK_THRESHOLD_CONFIG rows; run 07_risk_classification.sql.');
            RAISE_APPLICATION_ERROR(-20001, 'RISK_THRESHOLD_CONFIG not populated.');
        WHEN OTHERS THEN
            ROLLBACK;
            log_event('PR_RECALCULATE_RISK_CATEGORIES', 'FAILED', 0, SQLERRM);
            RAISE;
    END PR_RECALCULATE_RISK_CATEGORIES;

    PROCEDURE PR_GENERATE_RISK_SUMMARY IS
        v_overview VW_LOAN_OVERVIEW%ROWTYPE;
    BEGIN
        SELECT * INTO v_overview FROM VW_LOAN_OVERVIEW;

        DBMS_OUTPUT.PUT_LINE('=== LOAN PORTFOLIO RISK SUMMARY ===');
        DBMS_OUTPUT.PUT_LINE('Total Loans          : ' || v_overview.total_loans);
        DBMS_OUTPUT.PUT_LINE('Total Loan Amount ($): ' || v_overview.total_loan_amount);
        DBMS_OUTPUT.PUT_LINE('Matured Loans        : ' || v_overview.matured_loans);
        DBMS_OUTPUT.PUT_LINE('Defaulted Loans      : ' || v_overview.defaulted_loans);
        DBMS_OUTPUT.PUT_LINE('Default Rate (%)     : ' || v_overview.default_rate_pct);
        DBMS_OUTPUT.PUT_LINE('Defaulted Amount ($) : ' || v_overview.defaulted_loan_amount);
        DBMS_OUTPUT.PUT_LINE('--- Breakdown by Risk Category ---');

        FOR rec IN (
            SELECT risk_category, total_loans, matured_loans, default_rate_pct, avg_interest_rate_pct
            FROM VW_RISK_DISTRIBUTION
            ORDER BY CASE risk_category WHEN 'Low Risk' THEN 1 WHEN 'Medium Risk' THEN 2 ELSE 3 END
        ) LOOP
            DBMS_OUTPUT.PUT_LINE(
                RPAD(rec.risk_category, 14) ||
                ' | Loans=' || rec.total_loans ||
                ' | Matured=' || rec.matured_loans ||
                ' | DefaultRate=' || rec.default_rate_pct || '%' ||
                ' | AvgIntRate=' || rec.avg_interest_rate_pct || '%'
            );
        END LOOP;

        log_event('PR_GENERATE_RISK_SUMMARY', 'SUCCESS', v_overview.total_loans, 'Generated portfolio summary.');
    EXCEPTION
        WHEN OTHERS THEN
            log_event('PR_GENERATE_RISK_SUMMARY', 'FAILED', 0, SQLERRM);
            RAISE;
    END PR_GENERATE_RISK_SUMMARY;

END PKG_LOAN_RISK_ANALYTICS;
/

-- Example execution block (run in SQL Developer with DBMS_OUTPUT enabled):
-- SET SERVEROUTPUT ON;
-- DECLARE
--     v_invalid NUMBER;
--     v_updated NUMBER;
-- BEGIN
--     PKG_LOAN_RISK_ANALYTICS.PR_VALIDATE_LOAN_RECORDS(v_invalid);
--     PKG_LOAN_RISK_ANALYTICS.PR_RECALCULATE_RISK_CATEGORIES(30, v_updated);
--     PKG_LOAN_RISK_ANALYTICS.PR_GENERATE_RISK_SUMMARY;
-- END;
-- /
