OPTIONS (SKIP=1, ERRORS=50, ROWS=1000)
LOAD DATA
CHARACTERSET UTF8
INTO TABLE DIM_LOAN_STATUS
APPEND
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    loan_status_key,
    loan_status,
    default_flag,
    status_category,
    is_matured_flag
)
