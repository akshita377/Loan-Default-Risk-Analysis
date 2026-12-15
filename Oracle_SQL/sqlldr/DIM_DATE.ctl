OPTIONS (SKIP=1, ERRORS=50, ROWS=1000)
LOAD DATA
CHARACTERSET UTF8
INTO TABLE DIM_DATE
APPEND
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    date_key,
    full_date DATE "YYYY-MM-DD",
    issue_year,
    issue_quarter,
    quarter_label,
    issue_month,
    month_name,
    year_month
)
