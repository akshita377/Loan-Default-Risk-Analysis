# Power BI DAX Measures Specification

All measures below reside in a dedicated `_Measures` display folder/table in Power BI Desktop and operate over the Oracle Star Schema (`FACT_LOANS` + 6 Dimensions) with **single-direction 1:* relationships** from dimensions to `FACT_LOANS`.

> **Critical Governance Rule:** Ongoing / unresolved loans (`default_flag = BLANK()`) are included in portfolio volume (`Total Loans`, `Total Loan Amount`) **but strictly excluded from the `Matured Loans` denominator** used in `Default Rate` and `Fully Paid Rate`. This ensures exact parity with Python (`compute_portfolio_kpis`) and Oracle SQL (`VW_LOAN_OVERVIEW`).

---

## 1. Volume & Principal Exposure Measures

```dax
Total Loans =
COUNTROWS ( FACT_LOANS )
```

```dax
Total Loan Amount =
SUM ( FACT_LOANS[loan_amount] )
```

```dax
Average Loan Amount =
DIVIDE ( [Total Loan Amount], [Total Loans], BLANK () )
```

```dax
Defaulted Loan Amount =
CALCULATE (
    SUM ( FACT_LOANS[loan_amount] ),
    DIM_LOAN_STATUS[default_flag] = 1
)
```
*Note: `Defaulted Loan Amount` measures **original principal exposure at origination** on loans classified as defaulted, not actual net charge-off loss after principal repayments and recoveries.*

---

## 2. Outcome Counts & Matured Denominator Measures

```dax
Defaulted Loans =
CALCULATE (
    COUNTROWS ( FACT_LOANS ),
    DIM_LOAN_STATUS[default_flag] = 1
)
```

```dax
Fully Paid Loans =
CALCULATE (
    COUNTROWS ( FACT_LOANS ),
    DIM_LOAN_STATUS[default_flag] = 0
)
```

```dax
Matured Loans =
CALCULATE (
    COUNTROWS ( FACT_LOANS ),
    DIM_LOAN_STATUS[is_matured_flag] = 1
)
```

```dax
Ongoing Unresolved Loans =
CALCULATE (
    COUNTROWS ( FACT_LOANS ),
    DIM_LOAN_STATUS[is_matured_flag] = 0
)
```

---

## 3. Default & Repayment Rate Measures (Format: `0.00%`)

```dax
Default Rate =
DIVIDE ( [Defaulted Loans], [Matured Loans], BLANK () )
```

```dax
Fully Paid Rate =
DIVIDE ( [Fully Paid Loans], [Matured Loans], BLANK () )
```

---

## 4. Pricing & Borrower Financial Profile Measures

```dax
Average Interest Rate =
AVERAGE ( FACT_LOANS[interest_rate] ) / 100
```
*(Divide by 100 if `interest_rate` is stored as `13.56` representing `13.56%` so Power BI percentage formatting renders `13.56%`.)*

```dax
Weighted Average Interest Rate =
DIVIDE (
    SUMX ( FACT_LOANS, FACT_LOANS[interest_rate] * FACT_LOANS[loan_amount] ),
    [Total Loan Amount],
    BLANK ()
) / 100
```

```dax
Average Annual Income =
CALCULATE (
    AVERAGE ( FACT_LOANS[annual_income] ),
    FACT_LOANS[annual_income] > 0
)
```

```dax
Average DTI =
CALCULATE (
    AVERAGE ( FACT_LOANS[dti] ),
    FACT_LOANS[dti] >= 0
)
```

---

## 5. Portfolio Share & Sample-Size Guardrail Measures

```dax
Portfolio Share % =
DIVIDE (
    [Total Loans],
    CALCULATE ( [Total Loans], ALLSELECTED ( FACT_LOANS ) ),
    0
)
```

```dax
Sample Size Flag =
IF (
    [Matured Loans] >= 100,
    "Reliable (N >= 100)",
    "Low Sample (N < 100)"
)
```
*Use `Sample Size Flag` in conditional formatting or tooltips on `Purpose` and `Subgrade` visuals so small groups are visibly flagged.*

