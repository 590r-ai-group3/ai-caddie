"""Turn source documents into a flat list of text lines with formatting hints.

PDFs keep bold/italic information from PyMuPDF; plain-text and Markdown exports are
supported as a fallback (`**bold**` / `# heading` lines count as bold, `*term*` as italic).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field

BOLD_FLAG = 1 << 4
ITALIC_FLAG = 1 << 1


class Line(BaseModel):
    text: str
    page: int
    bold: bool = False
    italic_terms: list[str] = Field(default_factory=list)
    size: float = 0.0

    @property
    def is_break(self) -> bool:
        return not self.text


BREAK = "\x00"


def _norm_repeat(text: str) -> str:
    return re.sub(r"\d+", "#", text.strip().lower())


def merge_rule_opener(rows: list[tuple[float, Line]]) -> list[tuple[float, Line]]:
    """The printed Rule book opens each Rule with a sidebar: a bold "RULE" label, the
    title in large type and the number in very large type, often extracted after the
    Rule's first sections. Rewrite that into one "Rule 17 – Penalty Areas" line where
    the "RULE" label was, so the structure builder sees an ordinary Rule heading."""
    label = next((i for i, (_, ln) in enumerate(rows)
                  if ln.bold and ln.text.strip().upper() == "RULE"), None)
    number = next((i for i, (_, ln) in enumerate(rows)
                   if ln.size >= 30 and re.fullmatch(r"\d{1,2}", ln.text.strip())), None)
    if label is None or number is None:
        return rows
    title_idx = [i for i, (_, ln) in enumerate(rows)
                 if ln.text and 14.5 <= ln.size < 30 and i not in (label, number)
                 and not re.match(r"^rules?\b", ln.text, re.IGNORECASE)]
    title = " ".join(rows[i][1].text for i in title_idx)
    y, ln = rows[label]
    heading = Line(text=f"Rule {rows[number][1].text.strip()} – {title}".rstrip(" –"),
                   page=ln.page, bold=True, size=ln.size)
    drop = {number, *title_idx}
    return [(y, heading) if i == label else r for i, r in enumerate(rows) if i not in drop]


def parse_pdf(path: Path) -> list[Line]:
    doc = pymupdf.open(path)
    pages: list[list[tuple[float, Line]]] = []
    for pno, page in enumerate(doc, start=1):
        height = page.rect.height or 1
        rows: list[tuple[float, Line]] = []
        for block in page.get_text("dict")["blocks"]:
            if block.get("type") != 0:
                continue
            for line in block["lines"]:
                spans = [s for s in line["spans"] if s["text"].strip()]
                if not spans:
                    continue
                text = " ".join("".join(s["text"] for s in line["spans"]).split())
                bold = all(s["flags"] & BOLD_FLAG or "Bold" in s["font"] for s in spans)
                italic: list[str] = []
                run: list[str] = []
                for s in line["spans"]:
                    is_it = bool(s["flags"] & ITALIC_FLAG) or "Italic" in s["font"]
                    if is_it and s["text"].strip():
                        run.append(s["text"])
                    elif run:
                        italic.append(" ".join("".join(run).split()))
                        run = []
                if run:
                    italic.append(" ".join("".join(run).split()))
                y = line["bbox"][1] / height
                rows.append(
                    (y, Line(text=text, page=pno, bold=bold, italic_terms=italic,
                             size=max(s["size"] for s in spans)))
                )
            rows.append((-1.0, Line(text="", page=pno)))
        pages.append(merge_rule_opener(rows))

    # Drop running headers/footers: short lines near the top/bottom edge that repeat
    # on many pages (digits normalised so page numbers don't defeat the match).
    edge = Counter(
        _norm_repeat(ln.text)
        for rows in pages
        for y, ln in rows
        if ln.text and (0 <= y < 0.07 or y > 0.93)
    )
    threshold = max(3, len(pages) // 5)
    out: list[Line] = []
    for rows in pages:
        for y, ln in rows:
            if ln.text:
                near_edge = 0 <= y < 0.07 or y > 0.93
                if near_edge and (edge[_norm_repeat(ln.text)] >= threshold
                                  or re.fullmatch(r"\d{1,4}", ln.text)):
                    continue
            out.append(ln)
    return out


_MD_ITALIC = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)|_([^_]+)_")


def parse_text(path: Path) -> list[Line]:
    out: list[Line] = []
    page = 1
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s == "\f" or s.lower().startswith("<!-- page"):
            page += 1
            continue
        if not s:
            out.append(Line(text="", page=page))
            continue
        bold = False
        if s.startswith("#"):
            s, bold = s.lstrip("#").strip(), True
        if s.startswith("**") and s.endswith("**") and len(s) > 4:
            s, bold = s[2:-2].strip(), True
        italic = [a or b for a, b in _MD_ITALIC.findall(s)]
        s = _MD_ITALIC.sub(lambda m: m.group(1) or m.group(2), s).replace("**", "")
        out.append(Line(text=s, page=page, bold=bold, italic_terms=italic))
    return out


def parse_source(path: Path) -> list[Line]:
    if path.suffix.lower() == ".pdf":
        return parse_pdf(path)
    return parse_text(path)
