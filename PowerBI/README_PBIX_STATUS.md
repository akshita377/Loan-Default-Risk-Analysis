# Power BI `.pbix` Deliverable Status

`PowerBI/Loan_Default_Dashboard.pbix` is **not present** yet because:
1. Microsoft Power BI Desktop is not installed in this environment (nor is `.pbix` a plain-text format that can be safely authored without Power BI Desktop).
2. The raw dataset (`accepted_2007_to_2018Q4.csv`) and live Oracle Database instance are not yet connected in this environment.

## Completed Specifications Ready for Build
- `PowerBI/DAX_Measures.md`: Exact DAX formulas for all portfolio KPIs and sample-size flags.
- `PowerBI/Dashboard_Guide.md`: Complete Power Query transformations, Star Schema relationships, 3-page layout specifications, slicers, Grade-to-Subgrade drill-down hierarchy, color palette, and reconciliation steps.

## Steps to Complete `.pbix`
1. Download `accepted_2007_to_2018Q4.csv` and run `Python/run_pipeline.py`.
2. Load the Star Schema tables into Oracle Database (`Oracle_SQL/01`–`03` or `Python/load_to_oracle.py`).
3. Open Power BI Desktop on Windows, connect to Oracle Database, paste the DAX measures from `PowerBI/DAX_Measures.md`, build the 3 pages per `PowerBI/Dashboard_Guide.md`, save as `PowerBI/Loan_Default_Dashboard.pbix`, and export screenshots into `Screenshots/`.

