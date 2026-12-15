"""Pure-Python vector PDF report generator (zero external dependencies).

Produces clean, multi-page A4 PDF documents with title banners, section headings,
bulleted lists, callout boxes, and bordered tables using standard PDF Type1 fonts
(Helvetica, Helvetica-Bold, Courier). Used for Problem_Statement.pdf as well as
Data_Quality_Report.pdf and Insights_Summary.pdf when the pipeline runs.
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Iterable, Sequence


PAGE_W = 595.0  # A4 width in points
PAGE_H = 842.0  # A4 height in points
MARGIN_L = 45.0
MARGIN_R = 45.0
MARGIN_T = 50.0
MARGIN_B = 50.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R


def _escape_pdf_text(text: str) -> str:
    """Escape characters special to PDF literal strings and normalize non-ASCII."""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00d7": "x",
        "\u2265": ">=",
        "\u2264": "<=",
        "\u2194": "<->",
        "\u2192": "->",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    cleaned = text.encode("latin-1", errors="replace").decode("latin-1")
    return cleaned.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class SimplePDFBuilder:
    """Lightweight multi-page A4 PDF builder supporting banners, headings, tables, and bullets."""

    def __init__(self, doc_title: str, subtitle: str = "") -> None:
        self.doc_title = doc_title
        self.subtitle = subtitle
        self.pages: list[list[str]] = []
        self._ops: list[str] = []
        self.y = PAGE_H - MARGIN_T
        self._new_page(first=True)

    def _new_page(self, first: bool = False) -> None:
        if self._ops:
            self.pages.append(self._ops)
        self._ops = []
        self.y = PAGE_H - MARGIN_T
        if not first:
            # Subtle running header
            self._draw_text(MARGIN_L, PAGE_H - 28, self.doc_title, size=8.5, font="F2", color=(0.39, 0.45, 0.55))
            self._draw_line(MARGIN_L, PAGE_H - 34, PAGE_W - MARGIN_R, PAGE_H - 34, color=(0.82, 0.85, 0.90), width=0.6)
            self.y = PAGE_H - 52

    def _ensure_space(self, needed_h: float) -> None:
        if self.y - needed_h < MARGIN_B:
            self._new_page(first=False)

    def _draw_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
        line_w: float = 0.8,
    ) -> None:
        if fill_rgb is not None:
            self._ops.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
        if stroke_rgb is not None:
            self._ops.append(f"{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG {line_w:.2f} w")
        op = "B" if (fill_rgb and stroke_rgb) else ("f" if fill_rgb else "S")
        self._ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}")

    def _draw_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: tuple[float, float, float] = (0.75, 0.80, 0.88),
        width: float = 0.8,
    ) -> None:
        self._ops.append(
            f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {width:.2f} w "
            f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S"
        )

    def _draw_text(
        self,
        x: float,
        y: float,
        text: str,
        size: float = 10.0,
        font: str = "F1",
        color: tuple[float, float, float] = (0.12, 0.16, 0.23),
    ) -> None:
        esc = _escape_pdf_text(text)
        self._ops.append(
            f"BT /{font} {size:.1f} Tf {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg "
            f"{x:.2f} {y:.2f} Td ({esc}) Tj ET"
        )

    def add_banner(self, tag: str, title: str, subtitle: str) -> None:
        banner_h = 74.0
        self._ensure_space(banner_h + 10)
        y_bot = self.y - banner_h
        self._draw_rect(MARGIN_L, y_bot, CONTENT_W, banner_h, fill_rgb=(0.118, 0.227, 0.541))
        self._draw_text(MARGIN_L + 14, self.y - 18, tag.upper(), size=8.0, font="F2", color=(0.58, 0.77, 0.99))
        self._draw_text(MARGIN_L + 14, self.y - 38, title, size=15.0, font="F2", color=(1.0, 1.0, 1.0))
        self._draw_text(MARGIN_L + 14, self.y - 57, subtitle, size=9.2, font="F1", color=(0.89, 0.93, 0.98))
        self.y = y_bot - 14

    def add_heading(self, text: str) -> None:
        self._ensure_space(28)
        self.y -= 6
        self._draw_text(MARGIN_L, self.y, text, size=12.2, font="F2", color=(0.118, 0.227, 0.541))
        self._draw_line(MARGIN_L, self.y - 4, PAGE_W - MARGIN_R, self.y - 4, color=(0.78, 0.83, 0.90), width=1.0)
        self.y -= 18

    def add_subheading(self, text: str) -> None:
        self._ensure_space(20)
        self.y -= 3
        self._draw_text(MARGIN_L, self.y, text, size=10.5, font="F2", color=(0.06, 0.09, 0.16))
        self.y -= 14

    def add_paragraph(self, text: str, size: float = 9.6, indent: float = 0.0) -> None:
        chars_per_line = int((CONTENT_W - indent) / (size * 0.50))
        lines = textwrap.wrap(text, width=max(chars_per_line, 25))
        for line in lines:
            self._ensure_space(14)
            self._draw_text(MARGIN_L + indent, self.y, line, size=size, font="F1")
            self.y -= 13.0
        self.y -= 4

    def add_bullets(self, items: Iterable[str], size: float = 9.5) -> None:
        chars_per_line = int((CONTENT_W - 16) / (size * 0.50))
        for item in items:
            wrapped = textwrap.wrap(item, width=max(chars_per_line, 25))
            for idx, line in enumerate(wrapped):
                self._ensure_space(13.5)
                if idx == 0:
                    self._draw_text(MARGIN_L + 6, self.y, "*", size=size, font="F2", color=(0.118, 0.227, 0.541))
                self._draw_text(MARGIN_L + 16, self.y, line, size=size, font="F1")
                self.y -= 12.8
            self.y -= 1.5
        self.y -= 3

    def add_callout(self, title: str, body: str, warn: bool = False) -> None:
        wrapped = textwrap.wrap(f"{title}: {body}", width=86)
        box_h = 14 + len(wrapped) * 12.5
        self._ensure_space(box_h + 8)
        y_bot = self.y - box_h
        bg = (1.0, 0.98, 0.92) if warn else (0.95, 0.97, 1.0)
        accent = (0.85, 0.47, 0.02) if warn else (0.118, 0.227, 0.541)
        self._draw_rect(MARGIN_L, y_bot, CONTENT_W, box_h, fill_rgb=bg, stroke_rgb=(0.85, 0.88, 0.92), line_w=0.6)
        self._draw_rect(MARGIN_L, y_bot, 4.0, box_h, fill_rgb=accent)
        curr_y = self.y - 13
        for idx, line in enumerate(wrapped):
            self._draw_text(MARGIN_L + 11, curr_y, line, size=9.2, font="F2" if idx == 0 else "F1")
            curr_y -= 12.2
        self.y = y_bot - 10

    def add_table(self, headers: Sequence[str], rows: Sequence[Sequence[str]], col_widths: Sequence[float]) -> None:
        if len(col_widths) != len(headers):
            raise ValueError("col_widths length must match headers length")
        scale = CONTENT_W / sum(col_widths)
        widths = [w * scale for w in col_widths]

        def draw_header(reserve_first_row: bool = False) -> None:
            hdr_h = 20.0
            self._ensure_space(hdr_h + (42.0 if reserve_first_row else 18.0))
            y_bot = self.y - hdr_h
            x = MARGIN_L
            for h_text, w in zip(headers, widths):
                self._draw_rect(x, y_bot, w, hdr_h, fill_rgb=(0.118, 0.227, 0.541), stroke_rgb=(0.8, 0.84, 0.9), line_w=0.5)
                self._draw_text(x + 5, y_bot + 6, h_text, size=8.4, font="F2", color=(1.0, 1.0, 1.0))
                x += w
            self.y = y_bot

        draw_header(reserve_first_row=True)
        for r_idx, row in enumerate(rows):
            wrapped_cells: list[list[str]] = []
            max_lines = 1
            for cell, w in zip(row, widths):
                chars = max(int((w - 10) / 4.5), 10)
                lines = textwrap.wrap(str(cell), width=chars) or [""]
                wrapped_cells.append(lines)
                max_lines = max(max_lines, len(lines))
            row_h = max(17.0, max_lines * 11.0 + 7.0)
            if self.y - row_h < MARGIN_B:
                self._new_page(first=False)
                draw_header(reserve_first_row=True)
            y_bot = self.y - row_h
            bg = (0.975, 0.982, 0.992) if (r_idx % 2 == 1) else (1.0, 1.0, 1.0)
            x = MARGIN_L
            for lines, w in zip(wrapped_cells, widths):
                self._draw_rect(x, y_bot, w, row_h, fill_rgb=bg, stroke_rgb=(0.80, 0.84, 0.90), line_w=0.5)
                ty = self.y - 11.5
                for line in lines:
                    self._draw_text(x + 5, ty, line, size=8.2, font="F1")
                    ty -= 11.0
                x += w
            self.y = y_bot
        self.y -= 10

    def save(self, output_path: str | Path) -> Path:
        if self._ops:
            self.pages.append(self._ops)
            self._ops = []

        total_pages = len(self.pages)
        # Add page footers
        final_streams: list[bytes] = []
        for idx, ops in enumerate(self.pages, start=1):
            footer = [
                f"0.78 0.82 0.88 RG 0.6 w {MARGIN_L:.2f} 32 m {PAGE_W - MARGIN_R:.2f} 32 l S",
                f"BT /F1 8.0 Tf 0.45 0.50 0.58 rg {MARGIN_L:.2f} 20 Td "
                f"({_escape_pdf_text(self.doc_title)}) Tj ET",
                f"BT /F1 8.0 Tf 0.45 0.50 0.58 rg {PAGE_W - MARGIN_R - 55:.2f} 20 Td "
                f"(Page {idx} of {total_pages}) Tj ET",
            ]
            stream_text = "\n".join(ops + footer) + "\n"
            final_streams.append(stream_text.encode("latin-1"))

        # Assemble PDF objects:
        # 1: Catalog, 2: Pages, 3: Font F1 (Helvetica), 4: Font F2 (Helvetica-Bold), 5: Font F3 (Courier)
        # Then pairs of (Page obj, Content stream obj)
        objects: list[bytes] = []
        page_obj_ids = [6 + i * 2 for i in range(total_pages)]
        kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {total_pages} >>".encode("ascii"))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")

        for i, stream in enumerate(final_streams):
            page_id = 6 + i * 2
            content_id = page_id + 1
            page_dict = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
            content_obj = (
                f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
                + stream
                + b"endstream"
            )
            objects.append(page_dict)
            objects.append(content_obj)

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for obj_num, obj_body in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{obj_num} 0 obj\n".encode("ascii"))
            out.extend(obj_body)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )

        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(bytes(out))
        return out_path


def build_problem_statement_pdf(output_path: str | Path) -> Path:
    """Generate Documentation/Problem_Statement.pdf with complete project charter and KPI definitions."""
    pdf = SimplePDFBuilder(
        doc_title="Loan Default Risk Analysis - Problem Statement & KPI Specification",
    )
    pdf.add_banner(
        tag="Credit Risk Analytics | Project Charter & KPI Definitions",
        title="Loan Default Risk Analysis (Python, Oracle SQL & Power BI)",
        subtitle="Problem Statement, Analytical Objectives, Scope Governance, and Standardized Portfolio KPIs",
    )

    pdf.add_heading("1. Business Background")
    pdf.add_paragraph(
        "Consumer lending institutions and online credit marketplaces originate unsecured personal loans across diverse "
        "borrower income tiers, credit grades, repayment terms, and borrowing purposes. While higher-risk grades carry higher "
        "contractual interest rates, elevated defaults erode net interest income and increase principal write-offs. Credit-risk "
        "teams require auditable historical analytics to evaluate default concentration across borrower and loan characteristics."
    )

    pdf.add_heading("2. Business Problem")
    pdf.add_paragraph(
        "Fragmented spreadsheets and inconsistent reporting definitions often create conflicting default metrics -- most notably "
        "when active/current loans are mixed into the default-rate denominator or when original defaulted principal is confused with "
        "actual net financial loss. The institution requires an end-to-end, reproducible analytics pipeline spanning Python data "
        "engineering, an Oracle Star Schema warehouse, and Power BI executive reporting with reconciled KPIs."
    )
    pdf.add_callout(
        "Analytical Boundary Notice",
        "This project performs historical descriptive and diagnostic risk analysis on past loan cohorts. It is NOT an approved "
        "credit-scoring or automated underwriting system. Observational correlations do not establish causality.",
        warn=True,
    )

    pdf.add_heading("3. Project Objectives")
    pdf.add_bullets([
        "Build a reproducible Python cleaning, validation, and feature-engineering pipeline for LendingClub historical loans.",
        "Design and deploy a Star Schema data warehouse in Oracle Database with PK/FK constraints, views, and PL/SQL procedures.",
        "Standardize 13 portfolio KPIs -- strictly excluding ongoing/unresolved loans from matured default-rate denominators.",
        "Specify and deliver an interactive 3-page Power BI dashboard with slicers, drill-downs, and DAX measures.",
        "Produce data-driven risk insights and lending-policy recommendations grounded in observed sample sizes.",
    ])

    pdf.add_heading("4. Scope & Pre-Loan vs. Post-Origination Boundary")
    pdf.add_bullets([
        "In Scope: Historical portfolio performance across LendingClub 2007-2018 Q4 loans using origination-time attributes "
        "(loan_amnt, funded_amnt, int_rate, term, grade, sub_grade, annual_inc, dti, emp_length, home_ownership, purpose, issue_d).",
        "Leakage Prevention: Post-origination servicing and recovery fields (out_prncp, total_pymnt, total_rec_prncp, recoveries, "
        "last_pymnt_d, last_fico_range_*, hardship_*, debt_settlement_*) are strictly excluded from pre-loan risk profiling.",
        "Principal Semantics: Defaulted Loan Amount represents original principal at origination on defaulted loans (gross exposure), "
        "explicitly distinguished from outstanding balance and net charge-off loss.",
    ])

    pdf.add_heading("5. Dataset Description & Stakeholders")
    pdf.add_paragraph(
        "Source: LendingClub Loan Data (Kaggle: wordsforthewise/lending-club), file accepted_2007_to_2018Q4.csv. "
        "Granularity is one row per originated loan listing (loan_id). Because member_id is null in the public Kaggle export, "
        "no synthetic borrower identifier or customer relationship is fabricated."
    )
    pdf.add_table(
        headers=["Stakeholder", "Decision Focus"],
        rows=[
            ["Chief Risk Officer / Credit Committee", "Portfolio default rate, defaulted principal exposure, and risk-tier mix."],
            ["Underwriting & Credit Policy Team", "Segment-level default rates across grades, DTI bands, income tiers, and purposes."],
            ["Pricing & Product Strategy Team", "Alignment of contractual interest rates and 36- vs 60-month terms with risk."],
            ["Data Engineering & BI Governance", "Data quality validation, Star Schema integrity, and cross-platform reconciliation."],
        ],
        col_widths=[190, 315],
    )

    pdf.add_heading("6. Core Analytical Questions")
    pdf.add_bullets([
        "1. Which loan grades and subgrades exhibit the highest observed default rates?",
        "2. How does borrower annual income relate to observed loan defaults?",
        "3. Which loan purposes show higher default rates (with minimum sample-size filtering)?",
        "4. Does debt-to-income (DTI) ratio correlate with observed default patterns?",
        "5. How do contractual interest rates differ across risk categories?",
        "6. Which borrower characteristics (employment length, home ownership, verification) associate with defaults?",
        "7. What percentage of the matured loan portfolio has defaulted vs. fully paid?",
        "8. How much original principal is associated with defaulted loans?",
        "9. Which loan categories represent higher overall portfolio risk (volume x default rate)?",
        "10. What evidence-based recommendations can support credit-risk management?",
    ])

    pdf.add_heading("7. Assumptions, Limitations & Expected Outcomes")
    pdf.add_bullets([
        "Assumptions: Origination fields reflect data captured at application; self-reported income includes unverified records.",
        "Limitation - Right Censoring: Newer cohorts (2017-2018) contain more Current loans and fewer matured 60-month loans.",
        "Limitation - Correlation vs Causation: Historical segment differences reflect selection, pricing, and macro conditions.",
        "Limitation - Sample Size: Small segments are flagged and excluded from top-risk rankings when below minimum N thresholds.",
        "Expected Outcomes: Reproducible cleaning pipeline, Oracle Star Schema, reconciled KPIs, and actionable risk report.",
    ])

    pdf.add_heading("8. Target Variable Mapping (default_flag)")
    pdf.add_table(
        headers=["Category", "default_flag", "Mapped loan_status Values", "In Denominator?"],
        rows=[
            ["Defaulted", "1", "Charged Off; Default; Does not meet the credit policy. Status:Charged Off", "Yes (Numerator & Denominator)"],
            ["Fully Paid", "0", "Fully Paid; Does not meet the credit policy. Status:Fully Paid", "Yes (Denominator Only)"],
            ["Ongoing / Unresolved", "NULL", "Current; In Grace Period; Late (16-30 days); Late (31-120 days); Issued", "No (Excluded)"],
        ],
        col_widths=[105, 65, 225, 110],
    )

    pdf.add_heading("9. Standardized KPI Definitions")
    pdf.add_table(
        headers=["#", "KPI Name", "Formula / Definition", "Scope / Notes"],
        rows=[
            ["1", "Total Loans", "COUNT(loan_id)", "All valid loans in filter context"],
            ["2", "Total Loan Amount", "SUM(loan_amnt)", "Total original principal ($)"],
            ["3", "Defaulted Loans", "COUNT(WHERE default_flag = 1)", "Terminal defaulted/charged-off loans"],
            ["4", "Fully Paid Loans", "COUNT(WHERE default_flag = 0)", "Terminal fully repaid loans"],
            ["5", "Matured Loans", "Defaulted Loans + Fully Paid Loans", "Completed lifecycle denominator"],
            ["6", "Default Rate (%)", "(Defaulted Loans / Matured Loans) * 100", "Excludes ongoing/unresolved loans"],
            ["7", "Fully Paid Rate (%)", "(Fully Paid Loans / Matured Loans) * 100", "Excludes ongoing/unresolved loans"],
            ["8", "Average Loan Amount", "SUM(loan_amnt) / COUNT(loan_id)", "Mean original principal ($)"],
            ["9", "Average Interest Rate (%)", "AVG(interest_rate)", "Unweighted mean contractual rate"],
            ["10", "Defaulted Loan Amount", "SUM(loan_amnt WHERE default_flag = 1)", "Original principal exposure (not net loss)"],
            ["11", "Average Annual Income", "AVG(annual_income WHERE annual_income > 0)", "Mean borrower gross annual income ($)"],
            ["12", "Average DTI Ratio", "AVG(dti WHERE dti >= 0)", "Mean debt-to-income ratio (%)"],
            ["13", "Weighted Avg Interest Rate", "SUM(interest_rate * loan_amnt) / SUM(loan_amnt)", "Principal-weighted coupon (%)"],
        ],
        col_widths=[22, 125, 205, 153],
    )

    return pdf.save(output_path)


if __name__ == "__main__":
    out = build_problem_statement_pdf(
        Path(__file__).resolve().parent.parent / "Documentation" / "Problem_Statement.pdf"
    )
    print(f"Generated {out}")
