from __future__ import annotations

import re
import sys
from pathlib import Path

import win32com.client as win32


WD_FORMAT_XML_DOCUMENT = 16
WD_STYLE_NORMAL = -1
WD_STYLE_HEADING_1 = -2
WD_STYLE_HEADING_2 = -3
WD_STYLE_HEADING_3 = -4
WD_STYLE_TITLE = -63
WD_ALIGN_CENTER = 1
WD_ALIGN_LEFT = 0
WD_LINE_SPACE_1_5 = 1
WD_COLLAPSE_END = 0


def clean_inline(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("&nbsp;", " ")
    return text


def split_table_row(line: str) -> list[str]:
    return [clean_inline(part.strip()) for part in line.strip().strip("|").split("|")]


def is_sep_row(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells)


def parse_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        stripped = lines[i].strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            break
        cells = split_table_row(stripped)
        if not is_sep_row(cells):
            rows.append(cells)
        i += 1
    return rows, i


def set_normal_format(paragraph) -> None:
    paragraph.Range.Font.NameFarEast = "宋体"
    paragraph.Range.Font.Name = "Times New Roman"
    paragraph.Range.Font.Size = 12
    paragraph.Format.LineSpacingRule = WD_LINE_SPACE_1_5
    paragraph.Format.FirstLineIndent = 24
    paragraph.Format.SpaceAfter = 0
    paragraph.Format.Alignment = WD_ALIGN_LEFT


def insert_paragraph(doc, text: str, style: int = WD_STYLE_NORMAL, center: bool = False) -> None:
    rng = doc.Range(doc.Content.End - 1, doc.Content.End - 1)
    rng.InsertAfter(clean_inline(text) + "\r")
    para = doc.Paragraphs.Last
    try:
        para.Style = style
    except Exception:
        para.Style = WD_STYLE_NORMAL
    if style == WD_STYLE_NORMAL:
        set_normal_format(para)
    else:
        para.Range.Font.NameFarEast = "黑体" if style in (WD_STYLE_HEADING_1, WD_STYLE_HEADING_2, WD_STYLE_HEADING_3) else "宋体"
        para.Range.Font.Name = "Times New Roman"
        para.Range.Font.Bold = True
        para.Format.FirstLineIndent = 0
        para.Format.SpaceBefore = 6
        para.Format.SpaceAfter = 6
    if center:
        para.Format.Alignment = WD_ALIGN_CENTER


def insert_table(doc, rows: list[list[str]]) -> None:
    if not rows:
        return
    cols = max(len(r) for r in rows)
    rng = doc.Range(doc.Content.End - 1, doc.Content.End - 1)
    table = doc.Tables.Add(rng, len(rows), cols)
    table.Borders.Enable = True
    table.Range.Font.NameFarEast = "宋体"
    table.Range.Font.Name = "Times New Roman"
    table.Range.Font.Size = 10.5
    for r_idx, row in enumerate(rows, start=1):
        for c_idx in range(1, cols + 1):
            value = row[c_idx - 1] if c_idx <= len(row) else ""
            table.Cell(r_idx, c_idx).Range.Text = value
            table.Cell(r_idx, c_idx).Range.ParagraphFormat.Alignment = WD_ALIGN_CENTER if r_idx == 1 else WD_ALIGN_LEFT
            if r_idx == 1:
                table.Cell(r_idx, c_idx).Range.Font.Bold = True
    doc.Range(doc.Content.End - 1, doc.Content.End - 1).InsertAfter("\r")


def configure_page(doc) -> None:
    section = doc.Sections(1)
    section.PageSetup.TopMargin = 72
    section.PageSetup.BottomMargin = 72
    section.PageSetup.LeftMargin = 90
    section.PageSetup.RightMargin = 72


def write_markdown(doc, markdown: str) -> None:
    lines = markdown.splitlines()
    i = 0
    in_code = False
    code_lines: list[str] = []
    para_lines: list[str] = []

    def flush_para() -> None:
        if para_lines:
            text = " ".join(line.strip() for line in para_lines if line.strip())
            if text:
                insert_paragraph(doc, text)
            para_lines.clear()

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if stripped.startswith("```"):
            if in_code:
                insert_paragraph(doc, "\n".join(code_lines))
                code_lines.clear()
                in_code = False
            else:
                flush_para()
                in_code = True
            i += 1
            continue

        if in_code:
            code_lines.append(raw)
            i += 1
            continue

        if not stripped:
            flush_para()
            i += 1
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            flush_para()
            rows, i = parse_table(lines, i)
            insert_table(doc, rows)
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            flush_para()
            level = len(heading.group(1))
            text = clean_inline(heading.group(2))
            if level == 1 and doc.Paragraphs.Count <= 1:
                insert_paragraph(doc, text, WD_STYLE_TITLE, center=True)
            elif level == 1:
                insert_paragraph(doc, text, WD_STYLE_HEADING_1, center=True)
            elif level == 2:
                insert_paragraph(doc, text, WD_STYLE_HEADING_2)
            else:
                insert_paragraph(doc, text, WD_STYLE_HEADING_3)
            i += 1
            continue

        if stripped.startswith(">"):
            flush_para()
            insert_paragraph(doc, stripped.lstrip("> ").strip())
            i += 1
            continue

        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        ordered = re.match(r"^\d+\.\s+(.*)$", stripped)
        if bullet or ordered:
            flush_para()
            insert_paragraph(doc, "（1）" + clean_inline((bullet or ordered).group(1)))
            i += 1
            continue

        para_lines.append(raw)
        i += 1

    flush_para()


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: python md_to_word_template.py input.md template.doc output.docx")
        return 2

    md_path = Path(sys.argv[1]).resolve()
    template_path = Path(sys.argv[2]).resolve()
    output_path = Path(sys.argv[3]).resolve()

    markdown = md_path.read_text(encoding="utf-8")
    word = win32.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(str(template_path), ReadOnly=False)
        doc.Content.Delete()
        configure_page(doc)
        write_markdown(doc, markdown)
        doc.SaveAs2(str(output_path), FileFormat=WD_FORMAT_XML_DOCUMENT)
        doc.Close(False)
    finally:
        word.Quit()

    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
