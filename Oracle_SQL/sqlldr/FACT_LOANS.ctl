OPTIONS (SKIP=1, ERRORS=100, ROWS=50000, BINDSIZE=20971520, READSIZE=20971520)
LOAD DATA
CHARACTERSET UTF8
INTO TABLE FACT_LOANS
APPEND
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    loan_id,
    issue_date_key,
    grade_key,
    purpose_key,
    employment_key,
    loan_status_key,
    home_ownership_key,
    loan_amount,
    funded_amount,
    interest_rate,
    installment,
    term_months,
    annual_income,
    dti,
    verification_status,
    addr_state,
    fico_avg,
    income_category,
    loan_amount_category,
    interest_rate_category,
    dti_category,
    loan_age_months,
    risk_category,
    default_flag
)
