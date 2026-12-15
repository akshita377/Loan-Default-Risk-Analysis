"""Pure-Python Office Open XML (.docx) comprehensive project report generator.

Builds Documentation/Loan_Default_Risk_Analysis_Complete_Report.docx containing
the complete end-to-end project documentation, verified empirical results from
the LendingClub 2007-2018 Q4 dataset, embedded Star Schema & ER diagrams, Power BI
screenshots, Oracle SQL/PLSQL summary, and cross-platform reconciliation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image


MAX_IMG_WIDTH_EMU = int(6.3 * 914400)  # 6.3 inches within A4 margins


class DocxBuilder:
    """Lightweight Word (.docx) document generator using stdlib zipfile + OpenXML."""

    def __init__(self) -> None:
        self.body_elements: list[str] = []
        self.images: list[tuple[str, str, bytes]] = []  # (rId, filename, bytes)

    def add_title_page(self, title: str, subtitle: str, meta_lines: Sequence[str]) -> None:
        self.body_elements.append(
            f'<w:p><w:pPr><w:spacing w:before="1400" w:after="240"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="1E3A8A"/>'
            f'</w:pPr><w:r><w:rPr><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="44"/></w:rPr>'
            f'<w:t xml:space="preserve">  {escape(title)}  </w:t></w:r></w:p>'
        )
        self.body_elements.append(
            f'<w:p><w:pPr><w:spacing w:before="120" w:after="480"/></w:pPr>'
            f'<w:r><w:rPr><w:i/><w:color w:val="1E3A8A"/><w:sz w:val="26"/></w:rPr>'
            f'<w:t>{escape(subtitle)}</w:t></w:r></w:p>'
        )
        for line in meta_lines:
            self.body_elements.append(
                f'<w:p><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr>'
                f'<w:r><w:rPr><w:color w:val="334155"/><w:sz w:val="21"/></w:rPr>'
                f'<w:t>{escape(line)}</w:t></w:r></w:p>'
            )
        self.add_page_break()

    def add_page_break(self) -> None:
        self.body_elements.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def add_heading_1(self, text: str) -> None:
        self.body_elements.append(
            f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="300" w:after="120"/>'
            f'<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="1E3A8A"/></w:pBdr>'
            f'</w:pPr><w:r><w:rPr><w:b/><w:color w:val="1E3A8A"/><w:sz w:val="30"/></w:rPr>'
            f'<w:t>{escape(text)}</w:t></w:r></w:p>'
        )

    def add_heading_2(self, text: str) -> None:
        self.body_elements.append(
            f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="200" w:after="80"/></w:pPr>'
            f'<w:r><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="24"/></w:rPr>'
            f'<w:t>{escape(text)}</w:t></w:r></w:p>'
        )

    def add_paragraph(self, text: str, bold_prefix: str = "") -> None:
        prefix_xml = ""
        if bold_prefix:
            prefix_xml = (
                f'<w:r><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="21"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(bold_prefix)}</w:t></w:r>'
            )
        self.body_elements.append(
            f'<w:p><w:pPr><w:spacing w:before="40" w:after="110"/></w:pPr>'
            f'{prefix_xml}<w:r><w:rPr><w:color w:val="1E293B"/><w:sz w:val="21"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'
        )

    def add_callout(self, title: str, text: str) -> None:
        self.body_elements.append(
            f'<w:p><w:pPr><w:spacing w:before="100" w:after="140"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="FEF3C7"/>'
            f'<w:pBdr><w:left w:val="single" w:sz="24" w:space="8" w:color="D97706"/></w:pBdr>'
            f'<w:ind w:left="140" w:right="140"/></w:pPr>'
            f'<w:r><w:rPr><w:b/><w:color w:val="92400E"/><w:sz w:val="20"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(title)}: </w:t></w:r>'
            f'<w:r><w:rPr><w:color w:val="78350F"/><w:sz w:val="20"/></w:rPr>'
            f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'
        )

    def add_bullets(self, items: Iterable[str]) -> None:
        for item in items:
            self.body_elements.append(
                f'<w:p><w:pPr><w:spacing w:before="30" w:after="60"/>'
                f'<w:ind w:left="360" w:hanging="180"/></w:pPr>'
                f'<w:r><w:rPr><w:b/><w:color w:val="1E3A8A"/><w:sz w:val="21"/></w:rPr>'
                f'<w:t xml:space="preserve">•  </w:t></w:r>'
                f'<w:r><w:rPr><w:color w:val="1E293B"/><w:sz w:val="21"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(item)}</w:t></w:r></w:p>'
            )

    def add_code_block(self, lines: Sequence[str]) -> None:
        for line in lines:
            self.body_elements.append(
                f'<w:p><w:pPr><w:spacing w:before="10" w:after="10"/>'
                f'<w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/>'
                f'<w:ind w:left="180" w:right="180"/></w:pPr>'
                f'<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/><w:color w:val="0F172A"/><w:sz w:val="18"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>'
            )
        self.body_elements.append('<w:p><w:pPr><w:spacing w:after="80"/></w:pPr></w:p>')

    def add_table(self, headers: Sequence[str], rows: Sequence[Sequence[str]], col_widths: Sequence[int]) -> None:
        col_widths_dxa = col_widths
        tbl_borders = (
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '</w:tblBorders>'
        )
        grid_cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths_dxa)

        def make_row(cells: Sequence[str], is_header: bool, idx: int) -> str:
            fill = "1E3A8A" if is_header else ("F8FAFC" if idx % 2 == 1 else "FFFFFF")
            txt_color = "FFFFFF" if is_header else "1E293B"
            bold = "<w:b/>" if is_header else ""
            tr_pr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>" if is_header else "<w:trPr><w:cantSplit/></w:trPr>"
            cell_xml = []
            for cell_text, w in zip(cells, col_widths_dxa):
                cell_xml.append(
                    f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>'
                    f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
                    f'<w:tcMar><w:top w:w="70" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/>'
                    f'<w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tcMar></w:tcPr>'
                    f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
                    f'<w:r><w:rPr>{bold}<w:color w:val="{txt_color}"/><w:sz w:val="18"/></w:rPr>'
                    f'<w:t xml:space="preserve">{escape(str(cell_text))}</w:t></w:r></w:p></w:tc>'
                )
            return f"<w:tr>{tr_pr}{''.join(cell_xml)}</w:tr>"

        rows_xml = [make_row(headers, True, 0)]
        for i, r in enumerate(rows):
            rows_xml.append(make_row(r, False, i))

        self.body_elements.append(
            f'<w:tbl><w:tblPr><w:tblW w:w="{sum(col_widths_dxa)}" w:type="dxa"/>{tbl_borders}</w:tblPr>'
            f'<w:tblGrid>{grid_cols}</w:tblGrid>{"".join(rows_xml)}</w:tbl>'
            f'<w:p><w:pPr><w:spacing w:after="100"/></w:pPr></w:p>'
        )

    def add_image(self, image_path: Path, caption: str) -> None:
        if not image_path.exists():
            self.add_paragraph(f"[Image missing at {image_path}]")
            return
        with Image.open(image_path) as im:
            px_w, px_h = im.size
        cx = MAX_IMG_WIDTH_EMU
        cy = int(cx * (px_h / max(px_w, 1)))
        img_idx = len(self.images) + 1
        rid = f"rIdImg{img_idx}"
        media_name = f"image{img_idx}{image_path.suffix.lower()}"
        self.images.append((rid, media_name, image_path.read_bytes()))

        self.body_elements.append(
            f'<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="100" w:after="40"/></w:pPr>'
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{img_idx}" name="{escape(media_name)}"/>'
            f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{img_idx}" name="{escape(media_name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
        )
        self.body_elements.append(
            f'<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="0" w:after="160"/></w:pPr>'
            f'<w:r><w:rPr><w:i/><w:color w:val="475569"/><w:sz w:val="18"/></w:rPr>'
            f'<w:t>{escape(caption)}</w:t></w:r></w:p>'
        )

    def save(self, output_path: Path) -> Path:
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="jpg" ContentType="image/jpeg"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>'
        )
        img_rels = "".join(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{fname}"/>'
            for rid, fname, _ in self.images
        )
        doc_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{img_rels}'
            '</Relationships>'
        )
        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
            '<w:body>'
            + "".join(self.body_elements)
            + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
            '</w:body></w:document>'
        )

        # Validate generated XML well-formedness before writing zip
        ET.fromstring(document_xml.encode("utf-8"))
        ET.fromstring(doc_rels.encode("utf-8"))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            zf.writestr("word/document.xml", document_xml)
            for _, fname, data in self.images:
                zf.writestr(f"word/media/{fname}", data)
        return output_path


def build_complete_docx(project_root: Path) -> Path:
    doc = DocxBuilder()

    # Cover Page
    doc.add_title_page(
        title="Loan Default Risk Analysis",
        subtitle="End-to-End Credit Risk Analytics Using Python, Oracle SQL, PL/SQL & Power BI",
        meta_lines=[
            "Project Type: End-to-End Data Analytics, Data Engineering & Business Intelligence",
            "Author: Purvansh Singh",
            "Dataset: LendingClub Historical Loan Data (accepted_2007_to_2018Q4.csv)",
            "Observed Portfolio Scope: 2,260,701 Raw Rows -> 2,260,668 Valid Loans ($34.02B Principal)",
            "Database Warehouse: Oracle Database 21c Express Edition (Star Schema + PL/SQL)",
            "BI Visualization: Microsoft Power BI Desktop (DAX & 3-Page Interactive Dashboard)",
            "GitHub Repository: https://github.com/akshita377/Loan-Default-Risk-Analysis",
        ],
    )

    # Section 1
    doc.add_heading_1("1. Executive Summary & Problem Statement")
    doc.add_paragraph(
        "Consumer lending institutions originate personal loans across diverse credit grades, income tiers, "
        "debt-to-income (DTI) ratios, borrowing purposes, and repayment terms. Without unified definitions across "
        "data pipelines, relational warehouses, and executive dashboards, risk teams face inconsistent default-rate "
        "metrics—most commonly when active/current loans dilute default-rate denominators or when original defaulted "
        "principal exposure is confused with actual net charge-off loss."
    )
    doc.add_callout(
        "Analytical Boundary",
        "This project performs historical descriptive and diagnostic portfolio risk analysis. It is NOT an approved "
        "credit-scoring system or automated loan-approval engine. Observational relationships do not prove causation.",
    )
    doc.add_heading_2("Core Business Questions Addressed")
    doc.add_bullets([
        "Which loan grades and subgrades exhibit the highest observed default rates?",
        "How does borrower annual income relate to observed loan defaults?",
        "Which loan purposes are associated with higher default rates (with sample-size guardrails)?",
        "How does debt-to-income (DTI) ratio influence observed default patterns?",
        "How do contractual interest rates and loan terms (36 vs. 60 months) differ across risk tiers?",
        "What percentage of the matured loan portfolio has defaulted, and how much original principal is exposed?",
        "What evidence-based recommendations can support credit-risk monitoring and underwriting policy reviews?",
    ])

    # Section 2
    doc.add_heading_1("2. Dataset, Target Mapping & Standardized KPIs")
    doc.add_paragraph(
        "The analysis uses the public LendingClub dataset (accepted_2007_to_2018Q4.csv) at one-row-per-loan granularity "
        "(loan_id). Because member_id is 100.00% null in the public Kaggle export, no synthetic borrower ID or customer "
        "relationship was fabricated. Thirty-eight post-origination servicing and recovery fields (such as out_prncp, "
        "total_pymnt, recoveries, last_fico_range_*, hardship_*, and debt_settlement_*) are strictly excluded from pre-loan "
        "risk profiling to prevent data leakage."
    )
    doc.add_table(
        headers=["Outcome Category", "default_flag", "Mapped LendingClub loan_status Values", "In Default Rate Denominator?"],
        rows=[
            ["Defaulted", "1", "Charged Off; Default; Does not meet the credit policy. Status:Charged Off", "Yes (Numerator & Denominator)"],
            ["Fully Paid", "0", "Fully Paid; Does not meet the credit policy. Status:Fully Paid", "Yes (Denominator Only)"],
            ["Ongoing / Unresolved", "NULL", "Current; In Grace Period; Late (16-30/31-120 days); Issued", "No (Excluded)"],
        ],
        col_widths=[1700, 1100, 4400, 2540],
    )
    doc.add_heading_2("Observed Portfolio Headline KPIs (2,260,668 Valid Loans)")
    doc.add_table(
        headers=["KPI Name", "Formula / Governance Rule", "Observed Portfolio Value"],
        rows=[
            ["Total Valid Loans", "COUNT(loan_id)", "2,260,668"],
            ["Total Loan Amount", "SUM(loan_amount)", "$34,016,115,925.00"],
            ["Matured Loans (Denominator)", "Defaulted Loans + Fully Paid Loans", "1,348,099"],
            ["Defaulted Loans", "COUNT(WHERE default_flag = 1)", "269,360"],
            ["Fully Paid Loans", "COUNT(WHERE default_flag = 0)", "1,078,739"],
            ["Ongoing / Unresolved Loans", "COUNT(WHERE default_flag IS NULL)", "912,569"],
            ["Default Rate (%)", "(Defaulted Loans / Matured Loans) * 100", "19.98% (19.9807%)"],
            ["Fully Paid Rate (%)", "(Fully Paid Loans / Matured Loans) * 100", "80.02% (80.0193%)"],
            ["Defaulted Loan Amount", "SUM(loan_amount WHERE default_flag = 1) [Gross Exposure]", "$4,187,959,975.00"],
            ["Average Loan Amount", "SUM(loan_amount) / COUNT(loan_id)", "$15,046.93"],
            ["Average Interest Rate", "AVG(interest_rate)", "13.09% (13.0928%)"],
            ["Weighted Avg Interest Rate", "SUM(interest_rate * loan_amount) / SUM(loan_amount)", "13.38% (13.3823%)"],
            ["Average Annual Income", "AVG(annual_income WHERE annual_income > 0)", "$78,049.98"],
            ["Average DTI Ratio", "AVG(dti WHERE dti >= 0)", "18.82% (18.8242%)"],
        ],
        col_widths=[2500, 4540, 2700],
    )

    # Section 3
    doc.add_heading_1("3. Python Data Cleaning & Data Quality Audit")
    doc.add_paragraph(
        "Reusable data engineering logic lives in Python/loan_analytics.py and Python/run_pipeline.py, backed by three "
        "Jupyter notebooks (data_exploration.ipynb, data_cleaning.ipynb, data_quality_report.ipynb) and unit tests in "
        "Python/tests/test_loan_analytics.py (3/3 passing)."
    )
    doc.add_table(
        headers=["Cleaning Step", "Rows Before", "Rows After", "Affected", "Audit Notes"],
        rows=[
            ["1. Remove non-loan footer rows", "2,260,701", "2,260,668", "33", "Dropped summary/footer text lines without valid numeric listing IDs"],
            ["2. Deduplicate by loan id", "2,260,668", "2,260,668", "0", "Verified zero duplicate loan IDs across raw dataset"],
            ["3. Structural core validation", "2,260,668", "2,260,668", "0", "Verified loan_amnt > 0, 0 < int_rate <= 100, valid issue_d, non-null status"],
            ["4. Sanitize invalid income/DTI", "2,260,668", "2,260,668", "2", "Set negative income or impossible DTI (<0 or >999) to NaN; flagged 3x IQR outliers"],
        ],
        col_widths=[2200, 1200, 1200, 950, 4190],
    )
    doc.add_paragraph(
        "Missingness Profile: member_id is 100.00% missing in the raw CSV; hardship/post-origination columns such as "
        "orig_projected_additional_accrued_interest (99.62%) and hardship_reason (99.52%) are structurally sparse and excluded "
        "from pre-loan risk modeling. Cleaned data was exported to Dataset/cleaned_data.csv and 7 Star Schema CSVs "
        "(DIM_DATE=139, DIM_GRADE=35, DIM_PURPOSE=14, DIM_EMPLOYMENT=12, DIM_LOAN_STATUS=9, DIM_HOME_OWNERSHIP=4, FACT_LOANS=2,260,668)."
    )

    # Section 4
    doc.add_page_break()
    doc.add_heading_1("4. Database Architecture: Star Schema & ER Model")
    doc.add_paragraph(
        "The analytical warehouse implements a Star Schema centered on FACT_LOANS (grain: one row per loan_id) connected via "
        "1-to-Many (1:*) single-direction relationships to six dimension tables, plus RISK_THRESHOLD_CONFIG and ETL_LOAD_LOG "
        "for PL/SQL risk governance."
    )
    doc.add_image(project_root / "Documentation" / "Star_Schema.png", "Figure 1: Analytical Star Schema (FACT_LOANS and 6 Dimension Tables)")
    doc.add_image(project_root / "Documentation" / "ER_Diagram.png", "Figure 2: Oracle Entity-Relationship (ER) Diagram with PK/FK/CHECK Constraints")

    # Section 5
    doc.add_page_break()
    doc.add_heading_1("5. Oracle 21c XE Implementation & PL/SQL")
    doc.add_paragraph(
        "All warehouse objects were deployed to Oracle Database 21c Express Edition (service XEPDB1, schema loan_risk). "
        "Oracle SQL*Loader (Oracle_SQL/load_via_sqlldr.ps1) loaded all 7 Star Schema tables cleanly with 0 rejected rows."
    )
    doc.add_table(
        headers=["Script / Component", "Purpose & Verified Outcome"],
        rows=[
            ["01_create_tables.sql & 02_create_sequences.sql", "Created 6 dimensions, FACT_LOANS, RISK_THRESHOLD_CONFIG, ETL_LOAD_LOG, PK/FK/CHECK constraints, 9 B-tree indexes, and 6 sequences"],
            ["load_via_sqlldr.ps1 + sqlldr/*.ctl", "Loaded 2,260,668 FACT_LOANS rows + all 6 dimensions with zero bad records"],
            ["04_data_validation.sql", "Confirmed zero duplicate PKs, zero flag mismatches, and exact KPI parity with Python"],
            ["05_analysis_queries.sql", "15 analytical queries (Grade, Subgrade, Income, Purpose, Employment, DTI, Term, Rate, Yearly/Monthly trends, Top 5 purposes >= 100 matured)"],
            ["06_create_views.sql", "Created 7 reusable views (VW_LOAN_OVERVIEW through VW_RISK_DISTRIBUTION)"],
            ["07_risk_classification.sql", "Seeded RISK_THRESHOLD_CONFIG (<12% Low, 12%-21.99% Medium, >=22% High) and verified grade calibration"],
            ["08_plsql_procedures.sql", "Compiled & executed PKG_LOAN_RISK_ANALYTICS (PR_VALIDATE_LOAN_RECORDS, PR_RECALCULATE_RISK_CATEGORIES, PR_GENERATE_RISK_SUMMARY)"],
        ],
        col_widths=[3400, 6340],
    )
    doc.add_heading_2("Observed Oracle PL/SQL Summary Output (DBMS_OUTPUT)")
    doc.add_code_block([
        "=== LOAN PORTFOLIO RISK SUMMARY ===",
        "Total Loans          : 2260668",
        "Total Loan Amount ($): 34016115925",
        "Matured Loans        : 1348099",
        "Defaulted Loans      : 269360",
        "Default Rate (%)     : 19.98",
        "Defaulted Amount ($) : 4187959975",
        "Low Risk       | Loans=433027  | Matured=235193 | DefaultRate=6.04%  | AvgIntRate=7.08%",
        "Medium Risk    | Loans=663557  | Matured=393102 | DefaultRate=13.4%  | AvgIntRate=10.68%",
        "High Risk      | Loans=1164084 | Matured=719804 | DefaultRate=28.13% | AvgIntRate=16.71%",
    ])

    # Section 6
    doc.add_page_break()
    doc.add_heading_1("6. Power BI Dashboard & DAX Implementation")
    doc.add_paragraph(
        "Power BI Desktop connected directly to Oracle 21c XE (localhost:1521/XEPDB1) in Import mode using single-direction "
        "1:* relationships and a GRADE -> SUB_GRADE drill-down hierarchy. All DAX measures live in _Measures (PowerBI/DAX_Measures.md) "
        "and strictly exclude ongoing/unresolved loans from Default Rate and Fully Paid Rate denominators."
    )
    doc.add_image(project_root / "Screenshots" / "executive_overview.png", "Figure 3: Power BI Page 1 — Executive Overview")
    doc.add_image(project_root / "Screenshots" / "borrower_risk_analysis.png", "Figure 4: Power BI Page 2 — Borrower Risk Analysis")
    doc.add_image(project_root / "Screenshots" / "portfolio_risk_analysis.png", "Figure 5: Power BI Page 3 — Loan Grade & Portfolio Risk")

    # Section 7
    doc.add_page_break()
    doc.add_heading_1("7. Empirical Findings & Business Recommendations")
    doc.add_heading_2("7.1 Observed Default Rate by Loan Grade")
    doc.add_table(
        headers=["Grade", "Matured Loans", "Defaulted Loans", "Default Rate", "Defaulted Principal ($)", "Avg Int Rate", "Risk Tier"],
        rows=[
            ["A", "235,193", "14,214", "6.04%", "$195,214,425", "7.11%", "Low Risk"],
            ["B", "393,102", "52,661", "13.40%", "$713,524,700", "10.68%", "Medium Risk"],
            ["C", "382,323", "85,805", "22.44%", "$1,264,872,800", "14.02%", "High Risk"],
            ["D", "201,657", "61,264", "30.38%", "$979,331,100", "17.71%", "High Risk"],
            ["E", "94,192", "36,199", "38.43%", "$655,565,200", "21.11%", "High Risk"],
            ["F", "32,306", "14,585", "45.15%", "$285,068,350", "24.88%", "High Risk"],
            ["G", "9,326", "4,632", "49.67%", "$94,383,400", "27.54%", "High Risk"],
        ],
        col_widths=[900, 1450, 1450, 1250, 1950, 1300, 1440],
    )

    doc.add_heading_2("7.2 Observed Default Rate by Income, DTI & Loan Term")
    doc.add_table(
        headers=["Dimension", "Segment", "Matured Loans", "Defaulted Loans", "Default Rate", "Defaulted Principal ($)"],
        rows=[
            ["Income", "< $40K", "211,130", "50,179", "23.77%", "$441,379,850"],
            ["Income", "$40K - $69.9K", "525,963", "112,307", "21.35%", "$1,561,140,375"],
            ["Income", "$70K - $99.9K", "333,585", "62,674", "18.79%", "$1,174,613,750"],
            ["Income", "$100K - $149.9K", "193,035", "31,587", "16.36%", "$696,776,975"],
            ["Income", "$150K+", "84,382", "12,613", "14.95%", "$314,049,025"],
            ["DTI", "Low (< 10%)", "246,552", "36,800", "14.93%", "$553,199,675"],
            ["DTI", "Moderate (10% - 19.99%)", "563,149", "100,597", "17.86%", "$1,582,702,775"],
            ["DTI", "High (20% - 29.99%)", "409,337", "94,357", "23.05%", "$1,475,594,425"],
            ["DTI", "Very High (30%+)", "128,685", "37,535", "29.17%", "$575,097,850"],
            ["Term", "36 Months", "1,023,206", "163,926", "16.02%", "$2,063,629,675"],
            ["Term", "60 Months", "324,893", "105,434", "32.45%", "$2,124,330,300"],
        ],
        col_widths=[1200, 2200, 1450, 1450, 1300, 2140],
    )

    doc.add_heading_2("7.3 Observed Default Rate by Loan Purpose (Top 8 & Lowest Segments)")
    doc.add_table(
        headers=["Purpose", "Matured Loans", "Defaults", "Default Rate", "Defaulted Principal ($)", "Avg Int Rate"],
        rows=[
            ["small_business", "15,577", "4,652", "29.86%", "$79,242,950", "15.93%"],
            ["renewable_energy", "936", "222", "23.72%", "$2,386,400", "15.19%"],
            ["moving", "9,526", "2,229", "23.40%", "$19,976,325", "15.15%"],
            ["house", "7,298", "1,599", "21.91%", "$25,729,350", "15.41%"],
            ["medical", "15,614", "3,411", "21.85%", "$34,866,200", "14.01%"],
            ["debt_consolidation", "781,442", "165,327", "21.16%", "$2,680,397,825", "13.62%"],
            ["home_improvement", "87,721", "15,576", "17.76%", "$248,756,800", "12.80%"],
            ["credit_card", "295,625", "50,057", "16.93%", "$784,790,075", "11.79%"],
            ["car", "14,652", "2,157", "14.72%", "$22,491,275", "12.08%"],
            ["wedding", "2,350", "292", "12.43%", "$3,409,350", "14.16%"],
        ],
        col_widths=[2100, 1450, 1150, 1300, 2240, 1500],
    )

    doc.add_heading_2("7.4 Actionable Credit-Risk Recommendations")
    doc.add_bullets([
        "Concentrate Risk Monitoring on Grade C–D Volume: While Grades F–G have the highest default percentages (45.15%–49.67%), Grades C and D account for $2.24B combined defaulted principal exposure (53.6% of all defaulted dollars).",
        "Strengthen DTI & Term Affordability Reviews: 60-month loans default at double the rate of 36-month loans (32.45% vs. 16.02%), and Very High DTI (30%+) reaches 29.17%. Combining 60-month maturity with DTI >= 30% warrants enhanced income verification.",
        "Apply Purpose-Specific Underwriting Checks: Small business (29.86%) and debt consolidation ($2.68B defaulted principal) warrant dedicated cash-flow and debt-payoff validation rather than uniform unsecured rules.",
        "Track Net Loss Separately from Exposure: Pair original defaulted principal ($4.19B) with post-default recovery tracking (total_rec_prncp, recoveries) strictly for Loss Given Default (LGD) reserve reporting.",
    ])

    # Section 8
    doc.add_heading_1("8. Cross-Platform Testing & Reconciliation")
    doc.add_table(
        headers=["Metric", "Python Pipeline", "Oracle 21c XE PL/SQL", "Power BI Matrix / Cards", "Variance"],
        rows=[
            ["Total Loans", "2,260,668", "2,260,668", "2,260,668", "0"],
            ["Total Loan Amount", "$34,016,115,925.00", "$34,016,115,925", "$34.02bn", "$0.00"],
            ["Matured Loans", "1,348,099", "1,348,099", "1,348,099", "0"],
            ["Defaulted Loans", "269,360", "269,360", "269K (269,360)", "0"],
            ["Default Rate (Matured)", "19.9807%", "19.98%", "19.98%", "0.00%"],
            ["Defaulted Principal", "$4,187,959,975.00", "$4,187,959,975", "$4.19bn ($4,187,959,975)", "$0.00"],
        ],
        col_widths=[2100, 2100, 2000, 2340, 1200],
    )
    doc.add_paragraph(
        "Unit Testing & Portal: All 3 unit tests in Python/tests/test_loan_analytics.py passed (target mapping, "
        "matured-denominator KPI calculation, and Star Schema referential integrity). A standalone HTML showcase "
        "dashboard (index.html) is also included at the repository root."
    )

    # Section 9
    doc.add_heading_1("9. Limitations & Future Scope")
    doc.add_bullets([
        "Observational Data Only: Historical default rates reflect selection, pricing, and macroeconomic cycles rather than causal effects.",
        "Cohort Right-Censoring: Newer cohorts (2017–2018) contain more Current loans and fewer completed 60-month maturities.",
        "Gross Exposure vs. Net Loss: Defaulted Loan Amount reports principal at origination, not net write-off after repayments and recoveries.",
        "Future Scope: Add an out-of-time chronologically split predictive model using origination-only features, probability calibration, and automated Power BI scheduled refresh.",
    ])

    out_path = project_root / "Documentation" / "Loan_Default_Risk_Analysis_Complete_Report.docx"
    return doc.save(out_path)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    out = build_complete_docx(root)
    print(f"Generated DOCX: {out} ({out.stat().st_size:,} bytes)")
