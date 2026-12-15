-- ============================================================================
-- 03_load_data.sql
-- Purpose: Reliable data loading options for Dataset/cleaned_data.csv and
--          Dataset/star_schema/*.csv into Oracle Database.
--
-- IMPORTANT ARCHITECTURE NOTE:
--   Oracle Database cannot read a local client workstation CSV directly via
--   plain SQL unless an import mechanism is used:
--     OPTION 1 (Recommended): Run Python/load_to_oracle.py using python-oracledb
--       and environment variables ORACLE_USER, ORACLE_PASSWORD, ORACLE_DSN.
--       It loads Dataset/star_schema/*.csv directly in dimension-first order.
--     OPTION 2: Use Oracle SQL Developer Import Wizard (or SQL*Loader) to load
--       Dataset/cleaned_data.csv into STG_LOANS_CLEANED below, then execute the
--       transactional MERGE/INSERT block in this script to populate the Star Schema.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- OPTION 2 STAGING TABLE (For SQL Developer Import Wizard / SQL*Loader)
-- ----------------------------------------------------------------------------
CREATE TABLE STG_LOANS_CLEANED (
    id                      VARCHAR2(30),
    issue_d                 VARCHAR2(20),
    loan_amnt               NUMBER(12,2),
    funded_amnt             NUMBER(12,2),
    int_rate                NUMBER(6,2),
    installment             NUMBER(10,2),
    term_months             NUMBER(3),
    grade                   VARCHAR2(10),
    sub_grade               VARCHAR2(10),
    purpose                 VARCHAR2(60),
    purpose_group           VARCHAR2(50),
    emp_length              VARCHAR2(30),
    emp_length_years        NUMBER(4,1),
    emp_length_category     VARCHAR2(30),
    home_ownership          VARCHAR2(30),
    annual_inc              NUMBER(14,2),
    dti                     NUMBER(8,2),
    verification_status     VARCHAR2(30),
    addr_state              VARCHAR2(10),
    fico_avg                NUMBER(5,1),
    loan_status             VARCHAR2(80),
    status_category         VARCHAR2(30),
    is_matured_flag         NUMBER(1),
    default_flag            NUMBER(1),
    income_category         VARCHAR2(30),
    loan_amount_category    VARCHAR2(30),
    interest_rate_category  VARCHAR2(30),
    dti_category            VARCHAR2(30),
    loan_age_months         NUMBER(6,1),
    risk_category           VARCHAR2(20)
);

-- After importing Dataset/cleaned_data.csv into STG_LOANS_CLEANED via
-- SQL Developer (Right-click STG_LOANS_CLEANED -> Import Data...),
-- run the transactional population block below:

DECLARE
    v_fact_count NUMBER := 0;
BEGIN
    -- 1. Populate DIM_DATE
    MERGE INTO DIM_DATE tgt
    USING (
        SELECT DISTINCT
            TO_NUMBER(TO_CHAR(TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD'), 'YYYYMMDD')) AS date_key,
            TRUNC(TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD')) AS full_date,
            EXTRACT(YEAR FROM TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD')) AS issue_year,
            TO_NUMBER(TO_CHAR(TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD'), 'Q')) AS issue_quarter,
            'Q' || TO_CHAR(TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD'), 'Q') AS quarter_label,
            EXTRACT(MONTH FROM TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD')) AS issue_month,
            TRIM(TO_CHAR(TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD'), 'Month')) AS month_name,
            TO_CHAR(TO_DATE(SUBSTR(issue_d, 1, 10), 'YYYY-MM-DD'), 'YYYY-MM') AS year_month
        FROM STG_LOANS_CLEANED
        WHERE issue_d IS NOT NULL
    ) src
    ON (tgt.date_key = src.date_key)
    WHEN NOT MATCHED THEN
        INSERT (date_key, full_date, issue_year, issue_quarter, quarter_label, issue_month, month_name, year_month)
        VALUES (src.date_key, src.full_date, src.issue_year, src.issue_quarter, src.quarter_label, src.issue_month, src.month_name, src.year_month);

    -- 2. Populate DIM_GRADE
    MERGE INTO DIM_GRADE tgt
    USING (
        SELECT DISTINCT
            grade,
            sub_grade,
            CASE grade
                WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 WHEN 'D' THEN 4
                WHEN 'E' THEN 5 WHEN 'F' THEN 6 WHEN 'G' THEN 7 ELSE 99
            END AS grade_order
        FROM STG_LOANS_CLEANED
        WHERE sub_grade IS NOT NULL
    ) src
    ON (tgt.sub_grade = src.sub_grade)
    WHEN NOT MATCHED THEN
        INSERT (grade_key, grade, sub_grade, grade_order, sub_grade_order)
        VALUES (SEQ_GRADE_KEY.NEXTVAL, src.grade, src.sub_grade, src.grade_order, SEQ_GRADE_KEY.CURRVAL);

    -- 3. Populate DIM_PURPOSE
    MERGE INTO DIM_PURPOSE tgt
    USING (SELECT DISTINCT purpose, purpose_group FROM STG_LOANS_CLEANED WHERE purpose IS NOT NULL) src
    ON (tgt.purpose = src.purpose)
    WHEN NOT MATCHED THEN
        INSERT (purpose_key, purpose, purpose_group)
        VALUES (SEQ_PURPOSE_KEY.NEXTVAL, src.purpose, NVL(src.purpose_group, 'Other'));

    -- 4. Populate DIM_EMPLOYMENT
    MERGE INTO DIM_EMPLOYMENT tgt
    USING (
        SELECT DISTINCT emp_length, emp_length_years, emp_length_category
        FROM STG_LOANS_CLEANED
        WHERE emp_length IS NOT NULL
    ) src
    ON (tgt.employment_length = src.emp_length)
    WHEN NOT MATCHED THEN
        INSERT (employment_key, employment_length, emp_length_years, emp_length_category)
        VALUES (SEQ_EMPLOYMENT_KEY.NEXTVAL, src.emp_length, src.emp_length_years, NVL(src.emp_length_category, 'Unknown'));

    -- 5. Populate DIM_LOAN_STATUS
    MERGE INTO DIM_LOAN_STATUS tgt
    USING (
        SELECT DISTINCT loan_status, default_flag, status_category, is_matured_flag
        FROM STG_LOANS_CLEANED
        WHERE loan_status IS NOT NULL
    ) src
    ON (tgt.loan_status = src.loan_status)
    WHEN NOT MATCHED THEN
        INSERT (loan_status_key, loan_status, default_flag, status_category, is_matured_flag)
        VALUES (SEQ_LOAN_STATUS_KEY.NEXTVAL, src.loan_status, src.default_flag, src.status_category, src.is_matured_flag);

    -- 6. Populate DIM_HOME_OWNERSHIP
    MERGE INTO DIM_HOME_OWNERSHIP tgt
    USING (SELECT DISTINCT home_ownership FROM STG_LOANS_CLEANED WHERE home_ownership IS NOT NULL) src
    ON (tgt.home_ownership = src.home_ownership)
    WHEN NOT MATCHED THEN
        INSERT (home_ownership_key, home_ownership)
        VALUES (SEQ_HOME_OWNERSHIP_KEY.NEXTVAL, src.home_ownership);

    -- 7. Populate FACT_LOANS (Idempotent MERGE on loan_id)
    MERGE INTO FACT_LOANS tgt
    USING (
        SELECT
            s.id AS loan_id,
            TO_NUMBER(TO_CHAR(TO_DATE(SUBSTR(s.issue_d, 1, 10), 'YYYY-MM-DD'), 'YYYYMMDD')) AS issue_date_key,
            g.grade_key,
            p.purpose_key,
            e.employment_key,
            st.loan_status_key,
            h.home_ownership_key,
            s.loan_amnt AS loan_amount,
            s.funded_amnt AS funded_amount,
            s.int_rate AS interest_rate,
            s.installment,
            s.term_months,
            s.annual_inc AS annual_income,
            s.dti,
            s.verification_status,
            s.addr_state,
            s.fico_avg,
            s.income_category,
            s.loan_amount_category,
            s.interest_rate_category,
            s.dti_category,
            s.loan_age_months,
            s.risk_category,
            s.default_flag
        FROM STG_LOANS_CLEANED s
        JOIN DIM_GRADE g ON g.sub_grade = s.sub_grade
        JOIN DIM_PURPOSE p ON p.purpose = s.purpose
        JOIN DIM_EMPLOYMENT e ON e.employment_length = s.emp_length
        JOIN DIM_LOAN_STATUS st ON st.loan_status = s.loan_status
        JOIN DIM_HOME_OWNERSHIP h ON h.home_ownership = s.home_ownership
    ) src
    ON (tgt.loan_id = src.loan_id)
    WHEN NOT MATCHED THEN
        INSERT (
            loan_id, issue_date_key, grade_key, purpose_key, employment_key,
            loan_status_key, home_ownership_key, loan_amount, funded_amount,
            interest_rate, installment, term_months, annual_income, dti,
            verification_status, addr_state, fico_avg, income_category,
            loan_amount_category, interest_rate_category, dti_category,
            loan_age_months, risk_category, default_flag
        )
        VALUES (
            src.loan_id, src.issue_date_key, src.grade_key, src.purpose_key, src.employment_key,
            src.loan_status_key, src.home_ownership_key, src.loan_amount, src.funded_amount,
            src.interest_rate, src.installment, src.term_months, src.annual_income, src.dti,
            src.verification_status, src.addr_state, src.fico_avg, src.income_category,
            src.loan_amount_category, src.interest_rate_category, src.dti_category,
            src.loan_age_months, src.risk_category, src.default_flag
        );

    v_fact_count := SQL%ROWCOUNT;

    INSERT INTO ETL_LOAD_LOG (log_id, procedure_name, execution_status, records_processed, message)
    VALUES (SEQ_LOAD_LOG_ID.NEXTVAL, '03_LOAD_DATA_STG_TO_STAR', 'SUCCESS', v_fact_count, 'Merged cleaned loans into Star Schema');

    COMMIT;
EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;
        INSERT INTO ETL_LOAD_LOG (log_id, procedure_name, execution_status, records_processed, message)
        VALUES (SEQ_LOAD_LOG_ID.NEXTVAL, '03_LOAD_DATA_STG_TO_STAR', 'FAILED', 0, SUBSTR(SQLERRM, 1, 500));
        COMMIT;
        RAISE;
END;
/

