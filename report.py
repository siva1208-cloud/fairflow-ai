"""Client-facing pricing page and the Pricing Plan PDF (brief Section 3.3)."""
from datetime import date

from fpdf import FPDF

DISCLAIMER = "FairFlow AI provides planning estimates and is not financial, tax, or legal advice."


def client_page_markdown(sc, teacher="your teacher"):
    q = sc.q
    lines = [
        "# Class pricing: pay what is true for you this month", "",
        "| Level | Price per class | Who it is for |", "|---|---|---|",
        f"| Sustainer | ${q[0]:.0f} | You can pay a little extra so someone else can come. |",
        f"| Community | ${q[1]:.0f} | The standard price that keeps these classes running. |",
        f"| Supported | ${q[2]:.0f} | A lower price for a tighter season. |", "",
        "## How to choose",
        "- **No proof of income, ever.** Nobody will ask you why you chose a level.",
        "- Pick the level that fits this month. You can change levels any month.", "",
    ]
    if sc.k:
        lines += ["## Sponsored seats",
                  f"{sc.k} class(es) a month are paid for by a local sponsor and are free to attend. "
                  "Ask before or after class to reserve a seat.", ""]
    if sc.m:
        lines += ["## Pay-what-you-can",
                  f"{sc.m} session(s) a month are pay-what-you-can. Any amount, including nothing, is welcome.", ""]
    lines += ["## Want to sponsor a seat or a class?",
              "Businesses, congregations and neighbors can sponsor a class for the community. Talk to "
              f"{teacher} after class.", "", f"*{DISCLAIMER}*"]
    return "\n".join(lines)


def _latin(text):
    return (str(text).replace("—", "-").replace("–", "-").replace("’", "'")
            .replace("**", "").replace("*", "").encode("latin-1", "replace").decode("latin-1"))


class _PDF(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110)
        self.cell(0, 8, _latin(f"FairFlow AI - a Chicago Education Advocacy Cooperative program. {DISCLAIMER}"),
                  align="C")


def _heading(pdf, text, size=13):
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", size)
    pdf.set_text_color(30, 90, 78)
    pdf.multi_cell(0, 7, _latin(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(20)
    pdf.set_font("Helvetica", "", 10)


def _para(pdf, text):
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5.5, _latin(text), new_x="LMARGIN", new_y="NEXT")


def _table(pdf, rows, widths, header=True):
    for i, row in enumerate(rows):
        pdf.set_font("Helvetica", "B" if header and i == 0 else "", 9)
        for cell, w in zip(row, widths):
            pdf.cell(w, 6, _latin(cell)[:70], border=1)
        pdf.ln()


def markdown_to_pdf(md):
    pdf = _PDF()
    pdf.add_page()
    pdf.set_auto_page_break(True, margin=18)
    table = []
    for line in md.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not set("".join(cells)) <= set("-"):
                table.append(cells)
            continue
        if table:
            _table(pdf, table, [35, 35, 110])
            table = []
        if line.startswith("# "):
            _heading(pdf, line[2:], 16)
        elif line.startswith("## "):
            _heading(pdf, line[3:], 12)
        elif line.startswith("- "):
            _para(pdf, "  - " + line[2:])
        elif line.strip():
            _para(pdf, line)
    if table:
        _table(pdf, table, [35, 35, 110])
    return bytes(pdf.output())


def pricing_plan_pdf(metrics, sc, sim, assumptions, recs, client_md, instructor="Instructor"):
    pdf = _PDF()
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_page()
    _heading(pdf, "Pricing Plan", 20)
    _para(pdf, f"{instructor}  |  Prepared {date.today():%B %d, %Y} with FairFlow AI")

    _heading(pdf, "1. Where you are today")
    rows = [["Metric", "Value", "Source"]]
    for mt in metrics:
        val = f"{mt.value:.0%}" if mt.unit == "%" else f"{mt.value:,.2f} {mt.unit}"
        rows.append([mt.label, val, mt.tag])
    _table(pdf, rows, [85, 50, 45])

    _heading(pdf, "2. The plan")
    _para(pdf, f"Prices: Sustainer ${sc.q[0]:.0f}, Community ${sc.q[1]:.0f}, Supported ${sc.q[2]:.0f}. "
               f"{sc.classes_per_week:g} classes a week, {sc.k} sponsored class(es) a month at ${sc.G:,.0f}, "
               f"{sc.m} pay-what-you-can session(s) a month.")
    _para(pdf, f"Expected monthly earnings: ${sim['p50']:,.0f} (8 in 10 months between ${sim['p10']:,.0f} and "
               f"${sim['p90']:,.0f}). Chance of reaching your floor: {sim['prob_floor']:.0%}. "
               f"Subsidized seats per month: about {sim['seats_p50']:.0f}.")

    _heading(pdf, "3. Recommendations")
    for i, r in enumerate(recs, 1):
        _para(pdf, f"{i}. {r['title']}. {r['text']} (Based on: {'; '.join(r['cites'])})")

    _heading(pdf, "4. Every assumption in this plan")
    _table(pdf, [["Assumption", "Value", "Source"]] + [[a, str(v), s] for a, v, s in assumptions], [80, 55, 45])

    pdf.add_page()
    _heading(pdf, "5. Your client-facing pricing page")
    pdf_client = client_md.replace("# ", "## ", 1)
    for line in pdf_client.splitlines():
        if line.startswith("|") and "---" not in line:
            _para(pdf, "   ".join(c.strip() for c in line.strip("|").split("|")))
        elif line.startswith("## "):
            _heading(pdf, line[3:], 12)
        elif line.strip() and "---" not in line:
            _para(pdf, line.lstrip("- "))
    return bytes(pdf.output())
