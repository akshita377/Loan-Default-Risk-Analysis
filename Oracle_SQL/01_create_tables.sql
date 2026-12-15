-- ============================================================================
-- 01_create_tables.sql
-- Project: Loan Default Risk Analysis Using Python, Oracle SQL and Power BI
-- Purpose: Create Star Schema dimension tables, FACT_LOANS, configuration,
--          and audit logging tables with PK, FK, NOT NULL, CHECK constraints,
--          and analytical B-tree indexes.
-- Target:  Oracle Database (12c / 19c / 21c / 23ai compatible)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Dimension: DIM_DATE
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_key       NUMBER(8)     NOT NULL,
    full_date      DATE          NOT NULL,
    issue_year     NUMBER(4)     NOT NULL,
    issue_quarter  NUMBER(1)     NOT NULL,
    quarter_label  VARCHAR2(10)  NOT NULL,
    issue_month    NUMBER(2)     NOT NULL,
    month_name     VARCHAR2(15)  NOT NULL,
    year_month     VARCHAR2(7)   NOT NULL,
    CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
    CONSTRAINT uq_dim_date_full UNIQUE (full_date),
    CONSTRAINT chk_dim_date_qtr CHECK (issue_quarter BETWEEN 1 AND 4),
    CONSTRAINT chk_dim_date_mon CHECK (issue_month BETWEEN 1 AND 12)
);

-- ----------------------------------------------------------------------------
-- 2. Dimension: DIM_GRADE
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_GRADE (
    grade_key        NUMBER(10)   NOT NULL,
    grade            VARCHAR2(10) NOT NULL,
    sub_grade        VARCHAR2(10) NOT NULL,
    grade_order      NUMBER(2)    NOT NULL,
    sub_grade_order  NUMBER(3)    NOT NULL,
    CONSTRAINT pk_dim_grade PRIMARY KEY (grade_key),
    CONSTRAINT uq_dim_grade_sub UNIQUE (sub_grade)
);

-- ----------------------------------------------------------------------------
-- 3. Dimension: DIM_PURPOSE
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_PURPOSE (
    purpose_key    NUMBER(10)   NOT NULL,
    purpose        VARCHAR2(60) NOT NULL,
    purpose_group  VARCHAR2(50) NOT NULL,
    CONSTRAINT pk_dim_purpose PRIMARY KEY (purpose_key),
    CONSTRAINT uq_dim_purpose_name UNIQUE (purpose)
);

-- ----------------------------------------------------------------------------
-- 4. Dimension: DIM_EMPLOYMENT
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_EMPLOYMENT (
    employment_key       NUMBER(10)   NOT NULL,
    employment_length    VARCHAR2(30) NOT NULL,
    emp_length_years     NUMBER(4,1),
    emp_length_category  VARCHAR2(30) NOT NULL,
    CONSTRAINT pk_dim_employment PRIMARY KEY (employment_key),
    CONSTRAINT uq_dim_emp_len UNIQUE (employment_length)
);

-- ----------------------------------------------------------------------------
-- 5. Dimension: DIM_LOAN_STATUS
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_LOAN_STATUS (
    loan_status_key  NUMBER(10)   NOT NULL,
    loan_status      VARCHAR2(80) NOT NULL,
    default_flag     NUMBER(1),
    status_category  VARCHAR2(30) NOT NULL,
    is_matured_flag  NUMBER(1)    NOT NULL,
    CONSTRAINT pk_dim_loan_status PRIMARY KEY (loan_status_key),
    CONSTRAINT uq_dim_status_name UNIQUE (loan_status),
    CONSTRAINT chk_dim_status_flag CHECK (default_flag IN (0, 1) OR default_flag IS NULL),
    CONSTRAINT chk_dim_status_mat CHECK (is_matured_flag IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 6. Dimension: DIM_HOME_OWNERSHIP
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_HOME_OWNERSHIP (
    home_ownership_key  NUMBER(10)   NOT NULL,
    home_ownership      VARCHAR2(30) NOT NULL,
    CONSTRAINT pk_dim_home_ownership PRIMARY KEY (home_ownership_key),
    CONSTRAINT uq_dim_home_name UNIQUE (home_ownership)
);

-- ----------------------------------------------------------------------------
-- 7. Configuration & Audit Tables (PL/SQL & ETL Governance)
-- ----------------------------------------------------------------------------
CREATE TABLE RISK_THRESHOLD_CONFIG (
    risk_category         VARCHAR2(20)  NOT NULL,
    min_default_rate_pct  NUMBER(5,2)   NOT NULL,
    max_default_rate_pct  NUMBER(5,2)   NOT NULL,
    methodology_note      VARCHAR2(300) NOT NULL,
    updated_at            TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT pk_risk_threshold PRIMARY KEY (risk_category),
    CONSTRAINT chk_risk_cat_name CHECK (risk_category IN ('Low Risk', 'Medium Risk', 'High Risk')),
    CONSTRAINT chk_risk_range CHECK (min_default_rate_pct >= 0 AND max_default_rate_pct >= min_default_rate_pct)
);

CREATE TABLE ETL_LOAD_LOG (
    log_id             NUMBER(12)    NOT NULL,
    procedure_name     VARCHAR2(80)  NOT NULL,
    execution_status   VARCHAR2(20)  NOT NULL,
    records_processed  NUMBER(12)    DEFAULT 0,
    message            VARCHAR2(500),
    executed_at        TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT pk_etl_load_log PRIMARY KEY (log_id)
);

-- ----------------------------------------------------------------------------
-- 8. Fact Table: FACT_LOANS
--    Grain: One row per originated LendingClub loan listing (loan_id).
--    Note: member_id is null in public Kaggle export; no synthetic borrower ID.
-- ----------------------------------------------------------------------------
CREATE TABLE FACT_LOANS (
    loan_id                 VARCHAR2(30)  NOT NULL,
    issue_date_key          NUMBER(8)     NOT NULL,
    grade_key               NUMBER(10)    NOT NULL,
    purpose_key             NUMBER(10)    NOT NULL,
    employment_key          NUMBER(10)    NOT NULL,
    loan_status_key         NUMBER(10)    NOT NULL,
    home_ownership_key      NUMBER(10)    NOT NULL,
    loan_amount             NUMBER(12,2)  NOT NULL,
    funded_amount           NUMBER(12,2),
    interest_rate           NUMBER(6,2)   NOT NULL,
    installment             NUMBER(10,2),
    term_months             NUMBER(3),
    annual_income           NUMBER(14,2),
    dti                     NUMBER(8,2),
    verification_status     VARCHAR2(30),
    addr_state              VARCHAR2(10),
    fico_avg                NUMBER(5,1),
    income_category         VARCHAR2(30)  NOT NULL,
    loan_amount_category    VARCHAR2(30)  NOT NULL,
    interest_rate_category  VARCHAR2(30)  NOT NULL,
    dti_category            VARCHAR2(30)  NOT NULL,
    loan_age_months         NUMBER(6,1),
    risk_category           VARCHAR2(20)  NOT NULL,
    default_flag            NUMBER(1),
    created_at              TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT pk_fact_loans PRIMARY KEY (loan_id),
    CONSTRAINT fk_fact_date FOREIGN KEY (issue_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT fk_fact_grade FOREIGN KEY (grade_key) REFERENCES DIM_GRADE (grade_key),
    CONSTRAINT fk_fact_purpose FOREIGN KEY (purpose_key) REFERENCES DIM_PURPOSE (purpose_key),
    CONSTRAINT fk_fact_employment FOREIGN KEY (employment_key) REFERENCES DIM_EMPLOYMENT (employment_key),
    CONSTRAINT fk_fact_status FOREIGN KEY (loan_status_key) REFERENCES DIM_LOAN_STATUS (loan_status_key),
    CONSTRAINT fk_fact_home FOREIGN KEY (home_ownership_key) REFERENCES DIM_HOME_OWNERSHIP (home_ownership_key),
    CONSTRAINT chk_fact_loan_amt CHECK (loan_amount > 0),
    CONSTRAINT chk_fact_funded_amt CHECK (funded_amount >= 0 OR funded_amount IS NULL),
    CONSTRAINT chk_fact_int_rate CHECK (interest_rate > 0 AND interest_rate <= 100),
    CONSTRAINT chk_fact_term CHECK (term_months IN (36, 60) OR term_months IS NULL),
    CONSTRAINT chk_fact_annual_inc CHECK (annual_income >= 0 OR annual_income IS NULL),
    CONSTRAINT chk_fact_dti CHECK (dti >= 0 OR dti IS NULL),
    CONSTRAINT chk_fact_default_flag CHECK (default_flag IN (0, 1) OR default_flag IS NULL),
    CONSTRAINT chk_fact_risk_cat CHECK (risk_category IN ('Low Risk', 'Medium Risk', 'High Risk'))
);

-- ----------------------------------------------------------------------------
-- 9. Analytical Indexes on FACT_LOANS
-- ----------------------------------------------------------------------------
CREATE INDEX idx_fact_issue_date ON FACT_LOANS (issue_date_key);
CREATE INDEX idx_fact_grade ON FACT_LOANS (grade_key);
CREATE INDEX idx_fact_purpose ON FACT_LOANS (purpose_key);
CREATE INDEX idx_fact_employment ON FACT_LOANS (employment_key);
CREATE INDEX idx_fact_status ON FACT_LOANS (loan_status_key);
CREATE INDEX idx_fact_home ON FACT_LOANS (home_ownership_key);
CREATE INDEX idx_fact_default_flag ON FACT_LOANS (default_flag);
CREATE INDEX idx_fact_risk_category ON FACT_LOANS (risk_category);
CREATE INDEX idx_fact_income_dti ON FACT_LOANS (income_category, dti_category);

