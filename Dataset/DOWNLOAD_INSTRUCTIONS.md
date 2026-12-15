# Dataset Download & Setup Instructions

## Source Dataset
- **Dataset:** LendingClub Loan Data (2007–2018 Q4)
- **Kaggle URL:** https://www.kaggle.com/datasets/wordsforthewise/lending-club
- **Preferred File:** `accepted_2007_to_2018Q4.csv`

> **Important Notice:** Raw and cleaned LendingClub CSV files are excluded from version control (`.gitignore`) due to file size (>1.5 GB uncompressed) and Kaggle licensing/redistribution terms. No synthetic or fabricated loan records are included in this repository.

---

## Option 1: Manual Download from Kaggle
1. Sign in to Kaggle and open: https://www.kaggle.com/datasets/wordsforthewise/lending-club
2. Download the dataset archive and extract `accepted_2007_to_2018Q4.csv`.
3. Place or rename the file to:
   ```
   Loan-Default-Risk-Analysis/Dataset/raw_data.csv
   ```
   *(Alternatively, keep `Dataset/accepted_2007_to_2018Q4.csv` — the Python scripts automatically detect both `Dataset/raw_data.csv` and `Dataset/accepted_2007_to_2018Q4.csv`.)*

---

## Option 2: Download via Kaggle CLI
1. Install the Kaggle CLI (`pip install kaggle`) and configure your API token (`~/.kaggle/kaggle.json` or `%USERPROFILE%\.kaggle\kaggle.json`).
2. Run from the `Dataset/` directory:
   ```bash
   kaggle datasets download -d wordsforthewise/lending-club -f accepted_2007_to_2018Q4.csv -p . --unzip
   ```
3. Rename or copy `accepted_2007_to_2018Q4.csv` to `raw_data.csv` (or keep its original filename).

---

## Next Steps After Placing the Dataset
1. Run `Python/data_exploration.ipynb` (or `python Python/run_pipeline.py`) to inspect the actual schema, compute real missing-value percentages into `Dataset/data_dictionary.csv`, clean the records, and generate:
   - `Dataset/cleaned_data.csv`
   - `Dataset/star_schema/*.csv`
   - `Documentation/Data_Quality_Report.pdf`
   - `Documentation/Insights_Summary.pdf`
2. Load the Star Schema CSVs into Oracle Database using `Oracle_SQL/03_load_data.sql` or `Python/load_to_oracle.py`.
3. Connect Power BI Desktop to Oracle Database (or `Dataset/cleaned_data.csv`) following `PowerBI/Dashboard_Guide.md`.

