"""One-page PDF of the answers from this session."""
from fpdf import FPDF


def safe(text) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def build(facts, history) -> bytes:
    pdf = FPDF()
    pdf.add_page()

    def write(text, size, style=""):
        pdf.set_font("Helvetica", style, size)
        pdf.multi_cell(0, size * 0.55, safe(text), new_x="LMARGIN", new_y="NEXT")

    write("Shop sales report", 20, "B")
    pdf.ln(3)
    for label, value in facts:
        write(f"{label}: {value}", 11)
    for result in history:
        pdf.ln(5)
        write(result["title"], 13, "B")
        write(result["answer"], 11)
        for name, value in result["points"][:12]:
            write(f"   {name}: {value:,.0f}", 10)
    return bytes(pdf.output())
