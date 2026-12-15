"""LoanRisk Analytics - Streamlit Community Cloud entry point.

Auto-loads ``Dataset/sample_loans.csv`` (5,000 real LendingClub rows) and supports
live CSV uploads processed through the shared cleaning, feature-engineering,
risk-segmentation, and SQLite analytics pipeline.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
PYTHON_DIR = PROJECT_ROOT / "Python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from backend.db_builder import SAMPLE_CSV, normalize_and_clean_raw_df  # noqa: E402
from loan_analytics import assign_risk_categories, compute_portfolio_kpis  # noqa: E402

st.set_page_config(
    page_title="LoanRisk Analytics | Loan Default Risk Platform",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle dark fintech styling aligned with the project palette.
st.markdown(
    """
    <style>
    .stApp { background-color: #0F1E36; color: #F3EBDD; }
    section[data-testid="stSidebar"] { background-color: #162B4D; }
    div[data-testid="stMetric"] {
        background-color: #1A335C;
        border: 1px solid rgba(244, 201, 93, 0.25);
        border-radius: 10px;
        padding: 12px 16px;
    }
    div[data-testid="stMetricLabel"] p { color: #CBD5E1; font-size: 0.85rem; }
    div[data-testid="stMetricValue"] { color: #F4C95D; font-weight: 700; font-size: 1.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

PALETTE = {
    "bg": "#0F1E36",
    "card": "#1A335C",
    "blue": "#477DA8",
    "gold": "#F4C95D",
    "amber": "#E9AD45",
    "olive": "#71866A",
    "terracotta": "#C87958",
    "cream": "#F3EBDD",
}

PRESET_SQL = {
    "1. Overall Portfolio Summary": """
        SELECT
            COUNT(*) AS total_loans,
            ROUND(SUM(loan_amnt), 2) AS total_loan_amount,
            SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
            SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
            SUM(CASE WHEN default_flag = 0 THEN 1 ELSE 0 END) AS fully_paid_loans,
            ROUND(
                100.0 * SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
                2
            ) AS default_rate_pct
        FROM loans
    """,
    "2. Default Rate by Loan Grade": """
        SELECT
            grade,
            COUNT(*) AS total_loans,
            SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END) AS matured_loans,
            SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
            ROUND(AVG(int_rate), 2) AS avg_int_rate_pct,
            ROUND(
                100.0 * SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
                2
            ) AS default_rate_pct
        FROM loans
        GROUP BY grade
        ORDER BY grade
    """,
    "3. Default Rate by Loan Purpose": """
        SELECT
            purpose,
            COUNT(*) AS total_loans,
            SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END) AS defaulted_loans,
            ROUND(AVG(loan_amnt), 0) AS avg_loan_amnt,
            ROUND(
                100.0 * SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
                2
            ) AS default_rate_pct
        FROM loans
        GROUP BY purpose
        ORDER BY default_rate_pct DESC, total_loans DESC
    """,
    "4. Default Rate by Income Band": """
        SELECT
            income_category,
            COUNT(*) AS total_loans,
            ROUND(AVG(annual_inc), 0) AS avg_income,
            ROUND(AVG(dti), 2) AS avg_dti,
            ROUND(
                100.0 * SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
                2
            ) AS default_rate_pct
        FROM loans
        GROUP BY income_category
        ORDER BY avg_income ASC
    """,
    "5. Default Rate by Loan Term": """
        SELECT
            term,
            COUNT(*) AS total_loans,
            ROUND(AVG(int_rate), 2) AS avg_int_rate_pct,
            ROUND(
                100.0 * SUM(CASE WHEN default_flag = 1 THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN default_flag IN (0, 1) THEN 1 ELSE 0 END), 0),
                2
            ) AS default_rate_pct
        FROM loans
        GROUP BY term
        ORDER BY term
    """,
}


def _style_fig(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(26,51,92,0.45)",
        font_color=PALETTE["cream"],
        margin=dict(l=20, r=20, t=44, b=20),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.08)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.08)")
    return fig


@st.cache_data(show_spinner=False)
def _process_csv_bytes(file_bytes: bytes, source_label: str):
    from io import BytesIO

    raw_df = pd.read_csv(BytesIO(file_bytes), low_memory=False)
    cleaned_df, audit, schema_notes = normalize_and_clean_raw_df(raw_df)
    return raw_df.shape, cleaned_df, audit, schema_notes, source_label


def _load_default_dataset():
    if SAMPLE_CSV.exists():
        return _process_csv_bytes(SAMPLE_CSV.read_bytes(), f"Sample LendingClub Dataset ({SAMPLE_CSV.name})")
    return None


def _compute_group_default(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    if group_col not in df.columns or df.empty:
        return pd.DataFrame()
    matured = df[df["default_flag"].isin([0, 1])]
    total_counts = df.groupby(group_col, dropna=False).size().rename("total_loans")
    matured_stats = matured.groupby(group_col, dropna=False).agg(
        matured_loans=("default_flag", "count"),
        defaulted_loans=("default_flag", "sum"),
        avg_loan_amnt=("loan_amnt", "mean"),
        avg_int_rate=("int_rate", "mean"),
    )
    out = pd.concat([total_counts, matured_stats], axis=1).fillna(0).reset_index()
    out["default_rate_pct"] = (
        (out["defaulted_loans"] / out["matured_loans"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    return out


def _run_sqlite_query(df: pd.DataFrame, sql: str) -> pd.DataFrame:
    cols = [
        c
        for c in [
            "id",
            "issue_d",
            "issue_year",
            "loan_amnt",
            "term",
            "int_rate",
            "grade",
            "sub_grade",
            "emp_length",
            "home_ownership",
            "annual_inc",
            "income_category",
            "purpose",
            "dti",
            "loan_status",
            "default_flag",
            "risk_category",
        ]
        if c in df.columns
    ]
    conn = sqlite3.connect(":memory:")
    try:
        df[cols].to_sql("loans", conn, index=False, if_exists="replace")
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()


def main() -> None:
    st.title("LoanRisk Analytics")
    st.caption("Loan Default Risk Intelligence Platform — Real Data Cleaning, SQLite Analytics & Executive Insights")

    with st.sidebar:
        st.header("1. Dataset Control")
        uploaded = st.file_uploader(
            "Upload Loan CSV (LendingClub or custom schema)",
            type=["csv"],
            help="Supports standard LendingClub columns or aliases like loan_amount, annual_income, interest_rate, status.",
        )

        if uploaded is not None:
            raw_bytes = uploaded.getvalue()
            loaded = _process_csv_bytes(raw_bytes, f"Uploaded CSV ({uploaded.name}, {len(raw_bytes)/1024:.1f} KB)")
            st.success(f"Loaded {uploaded.name}")
        else:
            loaded = _load_default_dataset()

        if loaded is None:
            st.error("No dataset available. Please upload a CSV file to begin.")
            st.stop()

        raw_shape, cleaned_df, audit, schema_notes, source_label = loaded
        st.info(f"**Active Source:** {source_label}\n\nRaw: {raw_shape[0]:,} × {raw_shape[1]} | Cleaned: {len(cleaned_df):,}")

        st.header("2. Interactive Filters")
        grades = sorted(cleaned_df["grade"].dropna().unique().tolist()) if "grade" in cleaned_df.columns else []
        sel_grades = st.multiselect("Loan Grade", grades, default=grades)

        purposes = sorted(cleaned_df["purpose"].dropna().unique().tolist()) if "purpose" in cleaned_df.columns else []
        sel_purposes = st.multiselect("Loan Purpose", purposes, default=purposes)

        terms = sorted(cleaned_df["term"].dropna().unique().tolist()) if "term" in cleaned_df.columns else []
        sel_terms = st.multiselect("Loan Term", terms, default=terms)

        statuses = sorted(cleaned_df["loan_status"].dropna().unique().tolist()) if "loan_status" in cleaned_df.columns else []
        sel_statuses = st.multiselect("Loan Status", statuses, default=statuses)

    filtered_df = cleaned_df.copy()
    if sel_grades and "grade" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["grade"].isin(sel_grades)]
    if sel_purposes and "purpose" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["purpose"].isin(sel_purposes)]
    if sel_terms and "term" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["term"].isin(sel_terms)]
    if sel_statuses and "loan_status" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["loan_status"].isin(sel_statuses)]

    if filtered_df.empty:
        st.warning("No rows match your current sidebar filters. Adjust filters to see portfolio analytics.")
        st.stop()

    kpis = compute_portfolio_kpis(filtered_df)
    filtered_df, grade_risk_summary = assign_risk_categories(filtered_df)

    # Top KPI Strip
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Loans", f"{kpis['total_loans']:,}")
    c2.metric("Matured Loans", f"{kpis['matured_loans']:,}")
    c3.metric("Defaulted Loans", f"{kpis['defaulted_loans']:,}")
    c4.metric("Default Rate (Matured)", f"{kpis['default_rate_pct']:.2f}%")
    c5.metric("Total Principal", f"${kpis['total_loan_amount']:,.0f}")

    c6, c7, c8, c9, c10 = st.columns(5)
    c6.metric("Fully Paid Loans", f"{kpis['fully_paid_loans']:,}")
    c7.metric("Unresolved Loans", f"{kpis['unresolved_loans']:,}")
    c8.metric("Defaulted Principal", f"${kpis['defaulted_loan_amount']:,.0f}")
    avg_loan = filtered_df["loan_amnt"].mean() if "loan_amnt" in filtered_df.columns else 0.0
    avg_inc = filtered_df["annual_inc"].mean() if "annual_inc" in filtered_df.columns else 0.0
    c9.metric("Avg Loan Amount", f"${avg_loan:,.0f}")
    c10.metric("Avg Annual Income", f"${avg_inc:,.0f}")

    tab_overview, tab_risk, tab_sql, tab_data, tab_artifacts = st.tabs(
        [
            "Executive Overview",
            "Risk & Borrower Segments",
            "SQLite SQL Explorer",
            "Data Quality & Explorer",
            "Architecture & Full-Scale Results",
        ]
    )

    with tab_overview:
        col_a, col_b = st.columns(2)
        with col_a:
            grade_df = _compute_group_default(filtered_df, "grade")
            if not grade_df.empty:
                grade_df = grade_df.sort_values("grade")
                fig_grade = px.bar(
                    grade_df,
                    x="grade",
                    y="default_rate_pct",
                    color="default_rate_pct",
                    text="default_rate_pct",
                    color_continuous_scale=[PALETTE["olive"], PALETTE["gold"], PALETTE["terracotta"]],
                    title="Default Rate (%) by Loan Grade (Matured Loans Denominator)",
                )
                fig_grade.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                st.plotly_chart(_style_fig(fig_grade), width="stretch")

        with col_b:
            if "loan_status" in filtered_df.columns:
                status_counts = filtered_df["loan_status"].value_counts().reset_index()
                status_counts.columns = ["loan_status", "count"]
                fig_status = px.pie(
                    status_counts,
                    names="loan_status",
                    values="count",
                    hole=0.45,
                    title="Loan Status Distribution",
                    color_discrete_sequence=[PALETTE["olive"], PALETTE["terracotta"], PALETTE["blue"], PALETTE["gold"], PALETTE["amber"]],
                )
                st.plotly_chart(_style_fig(fig_status), width="stretch")

        col_c, col_d = st.columns(2)
        with col_c:
            purpose_df = _compute_group_default(filtered_df, "purpose")
            if not purpose_df.empty:
                purpose_df = purpose_df.sort_values("default_rate_pct", ascending=True).tail(10)
                fig_purpose = px.bar(
                    purpose_df,
                    x="default_rate_pct",
                    y="purpose",
                    orientation="h",
                    text="default_rate_pct",
                    color_discrete_sequence=[PALETTE["gold"]],
                    title="Top Loan Purposes by Default Rate (%)",
                )
                fig_purpose.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                st.plotly_chart(_style_fig(fig_purpose), width="stretch")

        with col_d:
            if "loan_amnt" in filtered_df.columns:
                fig_hist = px.histogram(
                    filtered_df,
                    x="loan_amnt",
                    nbins=25,
                    color="risk_category" if "risk_category" in filtered_df.columns else None,
                    title="Loan Amount Distribution by Observed Risk Band",
                    color_discrete_map={
                        "Low Risk": PALETTE["olive"],
                        "Medium Risk": PALETTE["gold"],
                        "High Risk": PALETTE["terracotta"],
                    },
                )
                st.plotly_chart(_style_fig(fig_hist), width="stretch")

        if not grade_df.empty:
            top_grade = grade_df.sort_values("default_rate_pct", ascending=False).iloc[0]
            low_grade = grade_df.sort_values("default_rate_pct", ascending=True).iloc[0]
            st.success(
                f"**Analytical Observation:** Among filtered matured loans, Grade **{top_grade['grade']}** shows the highest default rate "
                f"(**{top_grade['default_rate_pct']:.2f}%**, {int(top_grade['defaulted_loans']):,} defaults / {int(top_grade['matured_loans']):,} matured), "
                f"compared to Grade **{low_grade['grade']}** at **{low_grade['default_rate_pct']:.2f}%**."
            )

    with tab_risk:
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            inc_df = _compute_group_default(filtered_df, "income_category")
            order = ["< $40K", "$40K - $69.9K", "$70K - $99.9K", "$100K - $149.9K", "$150K+", "Unknown"]
            if not inc_df.empty:
                inc_df["sort_idx"] = inc_df["income_category"].apply(lambda x: order.index(x) if x in order else 99)
                inc_df = inc_df.sort_values("sort_idx")
                fig_inc = px.bar(
                    inc_df,
                    x="income_category",
                    y="default_rate_pct",
                    text="default_rate_pct",
                    color_discrete_sequence=[PALETTE["blue"]],
                    title="Default Rate (%) by Borrower Annual Income Band",
                )
                fig_inc.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                st.plotly_chart(_style_fig(fig_inc), width="stretch")

        with col_r2:
            term_df = _compute_group_default(filtered_df, "term")
            if not term_df.empty:
                fig_term = px.bar(
                    term_df,
                    x="term",
                    y="default_rate_pct",
                    text="default_rate_pct",
                    color="term",
                    color_discrete_sequence=[PALETTE["olive"], PALETTE["terracotta"]],
                    title="Default Rate (%) by Loan Term",
                )
                fig_term.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                st.plotly_chart(_style_fig(fig_term), width="stretch")

        st.subheader("Dynamic Grade Risk Bands (Low < 12%, Medium 12%-22%, High >= 22%)")
        st.dataframe(grade_risk_summary, width="stretch")

    with tab_sql:
        st.subheader("Live SQLite Analytical Queries")
        chosen_name = st.selectbox("Select Pre-Built Business Query", list(PRESET_SQL.keys()))
        custom_sql = st.text_area("SQL Query (Read-only SELECT against table `loans`)", value=PRESET_SQL[chosen_name].strip(), height=190)
        if st.button("Execute SQL Query", type="primary"):
            sql_clean = custom_sql.strip().rstrip(";")
            if not sql_clean.lower().startswith("select"):
                st.error("Only read-only SELECT queries are permitted here.")
            else:
                try:
                    res_df = _run_sqlite_query(filtered_df, sql_clean)
                    st.dataframe(res_df, width="stretch")
                except Exception as exc:
                    st.error(f"SQL Error: {exc}")
        else:
            res_df = _run_sqlite_query(filtered_df, PRESET_SQL[chosen_name].strip())
            st.dataframe(res_df, width="stretch")

    with tab_data:
        st.subheader("Data Cleaning Audit Trail")
        if audit:
            st.dataframe(pd.DataFrame(audit), width="stretch")
        if schema_notes:
            with st.expander("Schema Mapping Notes"):
                st.dataframe(pd.DataFrame(schema_notes), width="stretch")

        st.subheader("Filtered Dataset Preview & Export")
        st.dataframe(filtered_df.head(200), width="stretch")
        csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=f"Download Filtered Cleaned CSV ({len(filtered_df):,} rows)",
            data=csv_bytes,
            file_name="cleaned_filtered_loans.csv",
            mime="text/csv",
        )

    with tab_artifacts:
        st.subheader("Full 2.26M LendingClub + Oracle 21c XE Reconciliation")
        metrics_path = PROJECT_ROOT / "Documentation" / "python_reconciliation_metrics.json"
        if metrics_path.exists():
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            st.json(metrics)

        img_cols = st.columns(2)
        star_img = PROJECT_ROOT / "Documentation" / "Star_Schema.png"
        er_img = PROJECT_ROOT / "Documentation" / "ER_Diagram.png"
        if star_img.exists():
            img_cols[0].image(str(star_img), caption="Oracle 21c XE Star Schema", width="stretch")
        if er_img.exists():
            img_cols[1].image(str(er_img), caption="Entity-Relationship Diagram", width="stretch")

        st.subheader("Power BI Executive Dashboard Screenshots")
        shot_files = [
            ("Executive Overview", PROJECT_ROOT / "Screenshots" / "executive_overview.png"),
            ("Borrower Risk Analysis", PROJECT_ROOT / "Screenshots" / "borrower_risk_analysis.png"),
            ("Portfolio Risk Analysis", PROJECT_ROOT / "Screenshots" / "portfolio_risk_analysis.png"),
        ]
        for title, path in shot_files:
            if path.exists():
                st.image(str(path), caption=title, width="stretch")


if __name__ == "__main__":
    main()
