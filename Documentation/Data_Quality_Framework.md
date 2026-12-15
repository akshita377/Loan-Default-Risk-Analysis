# Data Quality Report Framework (Pending Dataset Execution)

> **Important Notice:** `Documentation/Data_Quality_Report.pdf` is generated automatically by `Python/run_pipeline.py` (or `Python/data_quality_report.ipynb`) from the actual `accepted_2007_to_2018Q4.csv` dataset. Because the raw dataset is not yet present in `Dataset/`, no fabricated quality numbers are reported here.

## Automated Checks Implemented
Once `Dataset/raw_data.csv` is placed and `Python/run_pipeline.py` runs, `Documentation/Data_Quality_Report.pdf` will report:
1. **Original vs. Final Row Counts** and step-by-step cleaning audit (`CleaningAuditStep`).
2. **Duplicate Analysis:** Exact count of duplicate `id` rows and non-loan footer rows removed.
3. **Missing-Value Profile:** Raw vs. cleaned missing percentages for top columns, plus automatic updates to `Dataset/data_dictionary.csv`.
4. **Invalid Record Handling:** Count of impossible negative incomes/DTIs sanitized to `NULL` without deleting valid borrowers.
5. **Outlier Summary:** Counts of Tukey-fence (`3 * IQR`) extreme income and DTI observations flagged via `is_income_outlier` and `is_dti_outlier`.
6. **Target Validation:** Exact counts of `default_flag = 1` (Defaulted), `0` (Fully Paid), and `NULL` (Ongoing/Unresolved).
7. **Star Schema Integrity:** Row counts and foreign-key coverage across `FACT_LOANS` and all 6 dimensions.

