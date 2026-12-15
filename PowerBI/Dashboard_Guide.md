# Power BI Dashboard Build Guide & Specification

> **Environment Status:** Power BI Desktop is not installed in this environment, so `PowerBI/Loan_Default_Dashboard.pbix` has **not** been generated. This guide provides the complete, exact specification to build `Loan_Default_Dashboard.pbix` in Power BI Desktop once Oracle Database (or `Dataset/cleaned_data.csv`) is loaded.

---

## 1. Data Connection & Power Query Setup

### Connecting to Oracle Database
1. Open **Power BI Desktop** -> **Get Data** -> **Database** -> **Oracle database**.
2. Enter the Oracle TNS / Easy Connect string (e.g., `localhost:1521/XEPDB1`) using **Import** mode (recommended for 2.2M+ row analytical responsiveness) or **DirectQuery** if real-time Oracle querying is required.
3. Authenticate with a read-only database user having `SELECT` privileges on the Star Schema tables (`FACT_LOANS`, `DIM_DATE`, `DIM_GRADE`, `DIM_PURPOSE`, `DIM_EMPLOYMENT`, `DIM_LOAN_STATUS`, `DIM_HOME_OWNERSHIP`).

### Power Query Transformations
Apply the following transformations in Power Query Editor before loading to the model:
- Verify data types:
  - Keys (`date_key`, `grade_key`, `purpose_key`, `employment_key`, `loan_status_key`, `home_ownership_key`, `default_flag`, `is_matured_flag`, `term_months`) -> `Whole Number`
  - Monetary & ratio columns (`loan_amount`, `funded_amount`, `interest_rate`, `installment`, `annual_income`, `dti`, `fico_avg`) -> `Decimal Number`
  - `DIM_DATE[full_date]` -> `Date`
  - `FACT_LOANS[loan_id]` -> `Text`
- Create custom sort-order columns (or sort by existing order columns in Model view):
  - Sort `DIM_GRADE[sub_grade]` by `DIM_GRADE[sub_grade_order]`
  - Sort `DIM_GRADE[grade]` by `DIM_GRADE[grade_order]`
  - Sort `DIM_DATE[year_month]` by `DIM_DATE[date_key]`
  - Sort `DIM_DATE[month_name]` by `DIM_DATE[issue_month]`
  - Add sort-order helper columns for `income_category`, `dti_category`, `interest_rate_category`, and `risk_category` (`Low Risk=1, Medium Risk=2, High Risk=3`).

---

## 2. Star Schema Data Model Relationships

Configure all relationships as **Many-to-One (`*:1`)**, **Single** cross-filter direction (Dimension filters Fact):

| From Table (Fact) | Column | To Table (Dimension) | Column | Cardinality | Cross-Filter |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `FACT_LOANS` | `issue_date_key` | `DIM_DATE` | `date_key` | `*:1` | Single |
| `FACT_LOANS` | `grade_key` | `DIM_GRADE` | `grade_key` | `*:1` | Single |
| `FACT_LOANS` | `purpose_key` | `DIM_PURPOSE` | `purpose_key` | `*:1` | Single |
| `FACT_LOANS` | `employment_key` | `DIM_EMPLOYMENT` | `employment_key` | `*:1` | Single |
| `FACT_LOANS` | `loan_status_key` | `DIM_LOAN_STATUS` | `loan_status_key` | `*:1` | Single |
| `FACT_LOANS` | `home_ownership_key` | `DIM_HOME_OWNERSHIP` | `home_ownership_key` | `*:1` | Single |

Create a `Grade Hierarchy` inside `DIM_GRADE`: `grade` -> `sub_grade` for interactive drill-down.
Create a `Date Hierarchy` inside `DIM_DATE`: `issue_year` -> `quarter_label` -> `month_name`.

---

## 3. Visual Design & Color Palette

- **Canvas Size:** 16:9 (`1280 x 720` or `1366 x 768`)
- **Color Palette (Consistent Financial Theme):**
  - Primary Navy: `#1E3A8A` (headers, Total Loans, Primary bars)
  - Teal / Fully Paid: `#0D9488` (Low Risk, Fully Paid)
  - Amber / Medium Risk: `#D97706` (Medium Risk, Warning badges)
  - Crimson / Defaulted: `#DC2626` (High Risk, Defaulted Loans, Default Rate line)
  - Neutral Slate / Ongoing: `#64748B` (Ongoing / Unresolved, subtitles)
  - Card Background: `#FFFFFF` with `#E2E8F0` 1px border on `#F8FAFC` canvas
- **Formatting Standards:**
  - Currency (`Total Loan Amount`, `Defaulted Loan Amount`, `Average Loan Amount`, `Average Annual Income`): `$#,##0` (KPI cards may use `$0.00B` / `$0.00M` display units with exact tooltip).
  - Percentages (`Default Rate`, `Fully Paid Rate`, `Average Interest Rate`): `0.00%`
  - Counts (`Total Loans`, `Defaulted Loans`, `Matured Loans`): `#,##0`

---

## 4. Page-by-Page Layout Specification

### PAGE 1: Executive Overview
- **Top Navigation Bar:** Page navigator buttons (`Executive Overview` | `Borrower Risk Analysis` | `Loan Grade & Portfolio Risk`) + `Clear All Slicers` bookmark button.
- **Left / Top Slicer Panel (4 Slicers):**
  1. `DIM_DATE[issue_year]` (Dropdown / Between slider)
  2. `DIM_GRADE[grade]` (Tile / Multi-select dropdown)
  3. `DIM_PURPOSE[purpose]` (Searchable dropdown)
  4. `FACT_LOANS[term_months]` (Horizontal tile: `36` | `60`)
- **KPI Cards Row (6 Cards):**
  1. `Total Loans`
  2. `Total Loan Amount`
  3. `Defaulted Loans`
  4. `Default Rate` *(Subtitle: Matured Loans Only)*
  5. `Fully Paid Rate` *(Subtitle: Matured Loans Only)*
  6. `Defaulted Loan Amount` *(Subtitle: Original Principal Exposure)*
- **Visuals (2x2 Grid):**
  1. **Loan Issuance Trend by Month** (Line & Stacked Column / Line chart): X=`DIM_DATE[year_month]`, Y=`[Total Loans]` and Secondary Y=`[Default Rate]`.
  2. **Default Rate by Loan Grade** (Clustered Bar/Column chart): X=`DIM_GRADE[grade]`, Y=`[Default Rate]`, Tooltips=`[Matured Loans]`, `[Defaulted Loans]`, `[Average Interest Rate]`.
  3. **Fully Paid vs Defaulted (and Ongoing) Distribution** (Donut chart): Legend=`DIM_LOAN_STATUS[status_category]`, Values=`[Total Loans]`, Data labels=`Category, Count & %`.
  4. **Loan Portfolio by Purpose** (Horizontal Bar chart, Top N or sorted by `[Total Loan Amount]`): Y=`DIM_PURPOSE[purpose]`, X=`[Total Loan Amount]`, Color saturation/tooltip=`[Default Rate]`.

### PAGE 2: Borrower Risk Analysis
- **Slicers (4 Slicers):**
  1. `FACT_LOANS[income_category]`
  2. `DIM_EMPLOYMENT[emp_length_category]`
  3. `DIM_HOME_OWNERSHIP[home_ownership]`
  4. `DIM_PURPOSE[purpose]`
- **Visuals (6 Charts):**
  1. **Default Rate by Income Category** (Column chart: X=`income_category`, Y=`[Default Rate]`, Tooltip=`[Matured Loans]`, `[Average DTI]`).
  2. **Default Rate by Employment Length** (Bar chart: Y=`DIM_EMPLOYMENT[emp_length_category]`, X=`[Default Rate]`).
  3. **Default Rate by DTI Category** (Column chart: X=`dti_category`, Y=`[Default Rate]`, Tooltip=`[Average Interest Rate]`).
  4. **Default Rate by Loan Purpose** (Horizontal Bar chart filtered by `[Matured Loans] >= 100` or displaying `[Sample Size Flag]` in tooltip).
  5. **Average Loan Amount by Risk Group** (Clustered Column chart: X=`risk_category`, Y=`[Average Loan Amount]`, Secondary=`[Average Annual Income]`).
  6. **Risk Category Distribution** (Stacked Bar / Donut chart: Legend=`risk_category`, Values=`[Total Loans]` & `[Defaulted Loan Amount]`).

### PAGE 3: Loan Grade and Portfolio Risk
- **Slicers:** `DIM_DATE[issue_year]`, `FACT_LOANS[risk_category]`, `FACT_LOANS[term_months]`.
- **Visuals (6 Charts with Drill-Down):**
  1. **Default Rate by Grade & Subgrade (Drill-Down)** (Column chart with `Grade Hierarchy` (`grade` -> `sub_grade`) on X-axis, `[Default Rate]` on Y-axis; enables clicking Grade to drill down to `A1..G5`).
  2. **Defaulted Loan Amount by Grade** (Column chart: X=`DIM_GRADE[grade]`, Y=`[Defaulted Loan Amount]`, Tooltip=`[Defaulted Loans]`, `[Total Loan Amount]`).
  3. **Interest Rate by Risk Category** (Clustered Column chart: X=`risk_category`, Y=`[Average Interest Rate]` & `[Weighted Average Interest Rate]`).
  4. **Loan Amount & Exposure by Risk Category** (Clustered Bar chart: Y=`risk_category`, X=`[Total Loan Amount]` & `[Defaulted Loan Amount]`).
  5. **Monthly Default Trend** (Line chart: X=`DIM_DATE[year_month]`, Y=`[Default Rate]`, Tooltip=`[Matured Loans]`, `[Defaulted Loans]`; note cohort right-censoring on recent months).
  6. **Grade-to-Subgrade Risk Matrix** (Matrix visual: Rows=`grade` -> `sub_grade` expandable hierarchy; Values=`[Total Loans]`, `[Matured Loans]`, `[Default Rate]`, `[Defaulted Loan Amount]`, `[Average Interest Rate]`).

---

## 5. Reconciliation Verification Steps

After building the PBIX file, clear all slicers and verify that the Page 1 KPI cards match `Oracle_SQL/04_data_validation.sql` Query #6 and `Documentation/python_reconciliation_metrics.json`:
- `Total Loans`
- `Total Loan Amount`
- `Matured Loans`
- `Defaulted Loans`
- `Default Rate`
- `Defaulted Loan Amount`

Capture screenshots of all three pages and save them to:
- `Screenshots/executive_overview.png`
- `Screenshots/borrower_risk_analysis.png`
- `Screenshots/portfolio_risk_analysis.png`

