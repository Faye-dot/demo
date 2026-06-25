import re
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.table import WD_TABLE_ALIGNMENT

doc = Document()
style = doc.styles['Normal']
font = style.font
font.name = 'PingFang SC'
font.size = Pt(11)

with open("/Users/lava/功能库/手机银行功能库-PRD.md", "r", encoding="utf-8") as f:
    lines = f.readlines()

i = 0
while i < len(lines):
    line = lines[i].rstrip()
    if not line:
        i += 1
        continue

    if line.startswith("# ") and not line.startswith("##"):
        doc.add_heading(line[2:], level=1)
    elif line.startswith("## "):
        doc.add_heading(line[3:], level=2)
    elif line.startswith("### "):
        doc.add_heading(line[4:], level=3)
    elif line.startswith("---"):
        p = doc.add_paragraph("─" * 60)
        p.runs[0].font.color.rgb = None
    elif line.startswith("> "):
        p = doc.add_paragraph(line[2:])
        for run in p.runs:
            run.italic = True
    elif line.startswith("```"):
        i += 1
        code_lines = []
        while i < len(lines) and not lines[i].rstrip().startswith("```"):
            code_lines.append(lines[i].rstrip())
            i += 1
        code_text = "\n".join(code_lines)
        p = doc.add_paragraph()
        run = p.add_run(code_text)
        run.font.name = "Menlo"
        run.font.size = Pt(9)
    elif line.startswith("|"):
        table_lines = []
        while i < len(lines) and lines[i].rstrip().startswith("|"):
            table_lines.append(lines[i].rstrip())
            i += 1
        i -= 1
        rows = []
        for tl in table_lines:
            cells = [c.strip() for c in tl.split("|")[1:-1]]
            if all(re.match(r"^[-:]+$", c) for c in cells):
                continue
            rows.append(cells)
        if rows:
            num_cols = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=num_cols, style='Table Grid')
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            for ri, row_cells in enumerate(rows):
                for ci, cell_text in enumerate(row_cells):
                    if ci < num_cols:
                        cell = table.cell(ri, ci)
                        cell.text = cell_text
                        for para in cell.paragraphs:
                            for run in para.runs:
                                run.font.size = Pt(9)
                                if ri == 0:
                                    run.bold = True
            doc.add_paragraph()
    else:
        text = line
        p = doc.add_paragraph()
        # Split by bold markers
        parts = re.split(r'(\*\*.+?\*\*|`.+?`)', text)
        for part in parts:
            if part.startswith('**') and part.endswith('**'):
                run = p.add_run(part[2:-2])
                run.bold = True
            elif part.startswith('`') and part.endswith('`'):
                run = p.add_run(part[1:-1])
                run.font.name = "Menlo"
                run.font.size = Pt(9)
            else:
                p.add_run(part)
    i += 1

for section in doc.sections:
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

doc.save("/Users/lava/功能库/手机银行功能库-PRD-V2.2.docx")
print("Done — PRD V2.2 saved")
