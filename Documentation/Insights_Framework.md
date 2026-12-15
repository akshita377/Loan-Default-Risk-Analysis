# Business Insights & Recommendations Framework (Pending Dataset Execution)

> **Important Notice:** No analytical findings or default percentages are fabricated in this repository. Once `Dataset/raw_data.csv` is placed and `Python/run_pipeline.py` (or `Oracle_SQL/05_analysis_queries.sql`) executes, `Documentation/Insights_Summary.pdf` is generated strictly from observed portfolio metrics.

## Analytical Questions Covered in `Insights_Summary.pdf`
1. **Loan Grades & Subgrades:** Which grades/subgrades show the highest observed matured-loan default rates?
2. **Annual Income:** How do observed default rates vary across `< $40K`, `$40K-$69.9K`, `$70K-$99.9K`, `$100K-$149.9K`, and `$150K+` tiers?
3. **Loan Purposes:** Which borrowing purposes exhibit elevated default rates (filtering `Matured Loans >= 100` to avoid small-sample noise)?
4. **Debt-to-Income (DTI):** How does leverage (`<10%`, `10-19.99%`, `20-29.99%`, `30%+`) relate to observed default rates?
5. **Employment Length:** What relationship exists between job tenure and observed default rate?
6. **Loan Duration (`term`):** How do 36-month vs. 60-month loans compare on default rate and interest rate?
7. **Defaulted Principal Exposure:** Which grades and risk categories account for the largest total original principal exposure (`Defaulted Loan Amount`)?
8. **Time Trends:** What origination volume and cohort default patterns appear over time (accounting for right-censoring in recent 2017–2018 cohorts)?

## Required Governance Structure per Insight
Each finding in the final report documents:
- **Finding** & **Supporting Metric** (with matured sample size $N$)
- **Business Interpretation** & **Potential Business Implication**
- **Recommendation** (risk-monitoring / policy review — never automated underwriting)
- **Limitations** (observational association only; gross original exposure vs. net loss; right-censoring)

