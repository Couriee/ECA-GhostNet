from __future__ import annotations

import html
import re
import sys
import zipfile
from pathlib import Path


NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def clean_inline(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text.strip()


def run(text: str, bold: bool = False, size: int = 24, east_asia: str = "宋体", latin: str = "Times New Roman") -> str:
    return (
        "<w:r><w:rPr>"
        f"<w:rFonts w:ascii=\"{latin}\" w:hAnsi=\"{latin}\" w:eastAsia=\"{east_asia}\"/>"
        f"<w:sz w:val=\"{size}\"/>"
        + ("<w:b/>" if bold else "")
        + "</w:rPr><w:t xml:space=\"preserve\">"
        + esc(text)
        + "</w:t></w:r>"
    )


def paragraph(
    text: str = "",
    *,
    size: int = 24,
    bold: bool = False,
    east_asia: str = "宋体",
    latin: str = "Times New Roman",
    align: str | None = None,
    first_line: int | None = 420,
    before: int = 0,
    after: int = 0,
    line: int = 360,
    page_break_before: bool = False,
    style: str | None = None,
) -> str:
    ppr = []
    if style:
        ppr.append(f"<w:pStyle w:val=\"{style}\"/>")
    if align:
        ppr.append(f"<w:jc w:val=\"{align}\"/>")
    if first_line is not None:
        ppr.append(f"<w:ind w:firstLine=\"{first_line}\"/>")
    if before or after:
        ppr.append(f"<w:spacing w:before=\"{before}\" w:after=\"{after}\" w:line=\"{line}\" w:lineRule=\"auto\"/>")
    else:
        ppr.append(f"<w:spacing w:line=\"{line}\" w:lineRule=\"auto\"/>")
    if page_break_before:
        ppr.append("<w:pageBreakBefore/>")
    runs = [run(clean_inline(text), bold=bold, size=size, east_asia=east_asia, latin=latin)]
    return f"<w:p><w:pPr>{''.join(ppr)}</w:pPr>{''.join(runs)}</w:p>"


def empty_paragraph() -> str:
    return paragraph("", first_line=None, after=0)


def parse_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        s = lines[i].strip()
        if not (s.startswith("|") and s.endswith("|")):
            break
        cells = [clean_inline(x.strip()) for x in s.strip("|").split("|")]
        if not all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells):
            rows.append(cells)
        i += 1
    return rows, i


def table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    cols = max(len(r) for r in rows)
    grid = "".join("<w:gridCol w:w=\"2400\"/>" for _ in range(cols))
    trs = []
    for r_idx, row in enumerate(rows, 1):
        tcs = []
        for c_idx in range(cols):
            value = row[c_idx] if c_idx < len(row) else ""
            tcs.append(
                "<w:tc><w:tcPr><w:tcW w:w=\"2400\" w:type=\"dxa\"/></w:tcPr>"
                + paragraph(
                    value,
                    size=21,
                    bold=(r_idx == 1),
                    align="center" if r_idx == 1 else "left",
                    first_line=None,
                    before=0,
                    after=0,
                    line=300,
                )
                + "</w:tc>"
            )
        trs.append(f"<w:tr>{''.join(tcs)}</w:tr>")
    return (
        "<w:tbl><w:tblPr><w:tblStyle w:val=\"TableGrid\"/><w:tblW w:w=\"0\" w:type=\"auto\"/>"
        "<w:tblBorders><w:top w:val=\"single\" w:sz=\"4\"/><w:left w:val=\"single\" w:sz=\"4\"/>"
        "<w:bottom w:val=\"single\" w:sz=\"4\"/><w:right w:val=\"single\" w:sz=\"4\"/>"
        "<w:insideH w:val=\"single\" w:sz=\"4\"/><w:insideV w:val=\"single\" w:sz=\"4\"/>"
        "</w:tblBorders></w:tblPr>"
        f"<w:tblGrid>{grid}</w:tblGrid>{''.join(trs)}</w:tbl>"
    )


def styles_xml() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{NS_W}">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/><w:sz w:val="24"/></w:rPr>
    <w:pPr><w:spacing w:line="360" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Title">
    <w:name w:val="Title"/>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/><w:sz w:val="32"/><w:b/></w:rPr>
    <w:pPr><w:jc w:val="center"/><w:spacing w:before="200" w:after="240" w:line="360" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="Heading 1"/>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/><w:sz w:val="30"/><w:b/></w:rPr>
    <w:pPr><w:jc w:val="left"/><w:spacing w:before="240" w:after="120" w:line="360" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="Heading 2"/>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/><w:sz w:val="28"/><w:b/></w:rPr>
    <w:pPr><w:jc w:val="left"/><w:spacing w:before="180" w:after="100" w:line="360" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="Heading 3"/>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/><w:sz w:val="26"/><w:b/></w:rPr>
    <w:pPr><w:jc w:val="left"/><w:spacing w:before="120" w:after="80" w:line="360" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Quote">
    <w:name w:val="Quote"/>
    <w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/><w:sz w:val="22"/><w:i/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Code">
    <w:name w:val="Code"/>
    <w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="宋体"/><w:sz w:val="20"/></w:rPr>
  </w:style>
  <w:style w:type="table" w:styleId="TableGrid">
    <w:name w:val="Table Grid"/>
    <w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4"/><w:left w:val="single" w:sz="4"/><w:bottom w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/><w:insideH w:val="single" w:sz="4"/><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>
  </w:style>
</w:styles>"""


def document_xml(body: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{NS_W}">
  <w:body>
    {body}
    <w:sectPr>
      <w:pgSz w:w="11906" w:h="16838"/>
      <w:pgMar w:top="1417" w:right="1417" w:bottom="1417" w:left="1701" w:header="708" w:footer="708" w:gutter="0"/>
      <w:cols w:space="708"/>
      <w:docGrid w:type="lines" w:linePitch="360"/>
    </w:sectPr>
  </w:body>
</w:document>"""


def md_to_body(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    in_code = False
    code_buf: list[str] = []
    para_buf: list[str] = []
    chapter_started = False
    in_catalog = False

    def flush_para() -> None:
        if para_buf:
            text = " ".join(x.strip() for x in para_buf if x.strip())
            if text and not text.startswith("说明："):
                out.append(paragraph(text))
            para_buf.clear()

    while i < len(lines):
        raw = lines[i]
        s = raw.strip()

        if s.startswith("```"):
            if in_code:
                out.append(paragraph("\n".join(code_buf), size=20, east_asia="Consolas", latin="Consolas", first_line=None, style="Code"))
                code_buf.clear()
                in_code = False
            else:
                flush_para()
                in_code = True
            i += 1
            continue

        if in_code:
            code_buf.append(raw)
            i += 1
            continue

        if not s:
            flush_para()
            i += 1
            continue

        if s.startswith("|") and s.endswith("|"):
            flush_para()
            rows, i = parse_table(lines, i)
            out.append(table(rows))
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush_para()
            level = len(m.group(1))
            text = clean_inline(m.group(2))
            if level == 1 and not chapter_started:
                out.append(paragraph(text, size=32, bold=True, east_asia="黑体", align="center", first_line=None, before=200, after=240, style="Title"))
                chapter_started = True
            elif text in {"摘要", "Abstract"}:
                out.append(paragraph(text, size=30, bold=True, east_asia="黑体", align="center", first_line=None, before=160, after=120, page_break_before=True, style="Heading1"))
            elif text == "目录":
                in_catalog = True
                out.append(paragraph(text, size=30, bold=True, east_asia="黑体", align="center", first_line=None, before=160, after=120, page_break_before=True, style="Heading1"))
            elif re.match(r"^第[一二三四五六七八九十]+章", text):
                in_catalog = False
                out.append(paragraph(text, size=30, bold=True, east_asia="黑体", first_line=None, before=240, after=120, page_break_before=True, style="Heading1"))
            elif re.match(r"^\d+\.\d+\.\d+", text):
                out.append(paragraph(text, size=26, bold=True, east_asia="黑体", first_line=None, before=120, after=80, style="Heading3"))
            elif re.match(r"^\d+\.\d+", text):
                out.append(paragraph(text, size=28, bold=True, east_asia="黑体", first_line=None, before=180, after=100, style="Heading2"))
            else:
                out.append(paragraph(text, size=28, bold=True, east_asia="黑体", first_line=None, before=180, after=100, style="Heading2"))
            i += 1
            continue

        if s.startswith(">"):
            flush_para()
            quote_text = s.lstrip("> ").strip()
            if quote_text.startswith("说明："):
                i += 1
                continue
            out.append(paragraph(quote_text, size=22, east_asia="宋体", first_line=None, before=60, after=60, style="Quote"))
            i += 1
            continue

        bullet = re.match(r"^[-*]\s+(.*)$", s)
        ordered = re.match(r"^\d+\.\s+(.*)$", s)
        if bullet or ordered:
            flush_para()
            item_text = clean_inline((bullet or ordered).group(1))
            if in_catalog:
                out.append(paragraph(item_text, size=24, east_asia="宋体", first_line=None, before=0, after=0))
            else:
                out.append(paragraph("（1）" + item_text, size=24, east_asia="宋体", first_line=420))
            i += 1
            continue

        if s == "目录":
            flush_para()
            in_catalog = True
            out.append(paragraph("目录", size=30, bold=True, east_asia="黑体", align="center", first_line=None, before=160, after=120, style="Heading1"))
            i += 1
            continue

        if in_catalog and re.match(r"^第[一二三四五六七八九十]+章", s):
            in_catalog = False

        para_buf.append(raw)
        i += 1

    flush_para()
    return "".join(out)


def build_docx(input_md: Path, output_docx: Path) -> None:
    md = input_md.read_text(encoding="utf-8")
    body = md_to_body(md)
    files = {
        "[Content_Types].xml": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>""",
        "_rels/.rels": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>""",
        "word/_rels/document.xml.rels": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>""",
        "word/document.xml": document_xml(body),
        "word/styles.xml": styles_xml(),
    }
    with zipfile.ZipFile(output_docx, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python md_to_docx_thesis.py input.md output.docx")
        return 2
    build_docx(Path(sys.argv[1]), Path(sys.argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
