"""Rebuild the Rules' numbered hierarchy from a flat list of lines.

Rules:            Rule 17 -> 17.1 -> 17.1d -> 17.1d(2)
Definitions:      one node per defined term (kind: rules, inside the Definitions section)
Interpretations:  "17.1d/2 – Title" (kind: guide), attached to their rule

Heading detection leans on numbering *sequence* (17.1 must follow 17, b must follow a),
which makes it robust to tables of contents, running headers and cross-references.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from ai_caddie.rules import ids
from ai_caddie.rules.ingest.parse_pdf import Line

RULE_RE = re.compile(r"^rule\s+(\d{1,2})\b\s*[–—:.-]?\s*(.*)$", re.IGNORECASE)
SECTION_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})\s+(\S.*)$")
FULL_SUB_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})([a-z])\s+(\S.*)$")
SUB_RE = re.compile(r"^([a-z])[.)]?\s+([A-Z].*)$")
SUBSUB_RE = re.compile(r"^\((\d{1,2})\)\s+(\S.*)$")
INTERP_RE = re.compile(r"^(\d{1,2}\.\d{1,2}[a-z]?(?:\(\d{1,2}\))?)/(\d{1,2})\s*[–—:-]\s*(.+)$")
DEF_INTERP_RE = re.compile(r"^([A-Z][A-Za-z’'\- ]{2,45})/(\d{1,2})\s*[–—:-]\s*(.+)$")
TOC_RE = re.compile(r"(\.{3,}|\s\d{1,3})$")
DEFINITIONS_HEAD_RE = re.compile(r"^definitions$", re.IGNORECASE)
TERM_RE = re.compile(r"^[A-Z][A-Za-z’'\-]*(?:\s+(?:[A-Z][A-Za-z’'\-]*|of|or|in|the|to|and))*$")

NodeType = Literal["rule", "definition", "interpretation"]


class Node(BaseModel):
    id: str
    type: NodeType
    title: str
    parent_id: str | None
    page: int
    lines: list[str] = Field(default_factory=list)
    italic_terms: list[str] = Field(default_factory=list)
    source: str = ""

    def add(self, line: Line) -> None:
        self.lines.append(line.text)
        self.italic_terms.extend(line.italic_terms)

    @property
    def text(self) -> str:
        paras, cur = [], []
        for ln in self.lines:
            if ln:
                cur.append(ln)
            elif cur:
                paras.append(" ".join(cur))
                cur = []
        if cur:
            paras.append(" ".join(cur))
        # rejoin words hyphenated across line breaks
        return "\n\n".join(re.sub(r"(\w)- (\w)", r"\1\2", p) for p in paras)


def _split_title(rest: str) -> tuple[str, str]:
    """'(2) Back-on-the-Line Relief. The player may…' -> (title, remaining text)."""
    m = re.match(r"^(.{3,110}?[.:])\s+(\S.*)$", rest)
    if m and len(m.group(1).split()) <= 14:
        return m.group(1).rstrip(".:"), m.group(2)
    return rest.rstrip(".:"), ""


def _headingish(text: str, bold: bool) -> bool:
    if TOC_RE.search(text):
        return False
    return bold or (len(text) <= 110 and not text.endswith((",", ";")))


class _Builder:
    def __init__(self, kind: str, source: str, has_bold: bool = False) -> None:
        self.kind = kind
        # When the source carries bold info, Rule/section headings must be bold.
        self.has_bold = has_bold
        self.source = source
        self.nodes: dict[str, Node] = {}
        self.order: list[str] = []
        self.rule = self.sec = self.subsub = 0
        self.sub = ""
        self.current: Node | None = None
        self.in_definitions = False
        self.pending_rule_title: Node | None = None

    # -- node helpers ----------------------------------------------------------------
    def _open(self, node_id: str, ntype: NodeType, title: str, parent: str | None,
              page: int) -> Node:
        node = self.nodes.get(node_id)
        if node is None:
            node = Node(id=node_id, type=ntype, title=title.strip(), parent_id=parent,
                        page=page, source=self.source)
            self.nodes[node_id] = node
            self.order.append(node_id)
        self.current = node
        return node

    def _emit_rules(self) -> bool:
        return self.kind == "rules"

    def _reset_rules(self) -> None:
        """A second 'Rule 1' means what we saw so far was a table of contents."""
        for nid in [n for n in self.order if self.nodes[n].type == "rule"]:
            del self.nodes[nid]
            self.order.remove(nid)

    # -- line handlers ---------------------------------------------------------------
    def _try_rule(self, ln: Line) -> bool:
        m = RULE_RE.match(ln.text)
        if not m:
            return False
        n, title = int(m.group(1)), m.group(2).strip()
        if self.has_bold and not ln.bold:
            return False
        if n == 1 and self.rule >= 1:
            self._reset_rules()
        elif not (n == self.rule + 1 or (ln.bold and n > self.rule and len(title) <= 80)):
            return False
        if title and not _headingish(title, ln.bold):
            return False
        self.rule, self.sec, self.sub, self.subsub = n, 0, "", 0
        self.in_definitions = False
        node = self._open(str(n), "rule", title, None, ln.page)
        self.pending_rule_title = node if not title else None
        if not self._emit_rules():
            self.current = None
        return True

    def _try_section(self, ln: Line) -> bool:
        m = FULL_SUB_RE.match(ln.text)
        if m and int(m.group(1)) == self.rule and int(m.group(2)) >= self.sec:
            if not _headingish(m.group(4), ln.bold):
                return False
            sec, sub = int(m.group(2)), m.group(3)
            if sec != self.sec:
                self.sec = sec
                self._open(f"{self.rule}.{sec}", "rule", "", str(self.rule), ln.page)
            self.sub, self.subsub = sub, 0
            self._open(f"{self.rule}.{sec}{sub}", "rule", m.group(4),
                       f"{self.rule}.{sec}", ln.page)
            if not self._emit_rules():
                self.current = None
            return True
        m = SECTION_RE.match(ln.text)
        if not m or int(m.group(1)) != self.rule or self.rule == 0:
            return False
        sec = int(m.group(2))
        if self.has_bold and not ln.bold:
            return False
        if not (self.sec < sec <= self.sec + 2) or not _headingish(m.group(3), ln.bold):
            return False
        self.sec, self.sub, self.subsub = sec, "", 0
        self._open(f"{self.rule}.{sec}", "rule", m.group(3), str(self.rule), ln.page)
        if not self._emit_rules():
            self.current = None
        return True

    def _try_sub(self, ln: Line) -> bool:
        if not self.sec:
            return False
        m = SUB_RE.match(ln.text)
        if not m:
            return False
        letter = m.group(1)
        expected = chr(ord(self.sub) + 1) if self.sub else "a"
        jump = ln.bold and letter > (self.sub or "`") and letter <= "l"
        if (letter != expected and not jump) or not _headingish(m.group(2), ln.bold):
            return False
        title, rest = _split_title(m.group(2))
        self.sub, self.subsub = letter, 0
        node = self._open(f"{self.rule}.{self.sec}{letter}", "rule", title,
                          f"{self.rule}.{self.sec}", ln.page)
        if rest and self._emit_rules():
            node.lines.append(rest)
            node.italic_terms.extend(ln.italic_terms)
        if not self._emit_rules():
            self.current = None
        return True

    def _try_subsub(self, ln: Line) -> bool:
        if not self.sub:
            return False
        m = SUBSUB_RE.match(ln.text)
        if not m or int(m.group(1)) != self.subsub + 1:
            return False
        self.subsub += 1
        title, rest = _split_title(m.group(2))
        base = f"{self.rule}.{self.sec}{self.sub}"
        node = self._open(f"{base}({self.subsub})", "rule", title, base, ln.page)
        if rest and self._emit_rules():
            node.lines.append(rest)
            node.italic_terms.extend(ln.italic_terms)
        if not self._emit_rules():
            self.current = None
        return True

    def _try_interp(self, ln: Line) -> bool:
        if self.kind != "guide":
            return False
        m = INTERP_RE.match(ln.text)
        if m:
            rule = ids.normalize(m.group(1))
            self._open(ids.interp_id(rule, m.group(2)), "interpretation", m.group(3),
                       rule, ln.page)
            return True
        m = DEF_INTERP_RE.match(ln.text)
        if m and not m.group(1).lower().startswith("rule"):
            parent = ids.def_id(m.group(1))
            self._open(f"interp:{parent}/{m.group(2)}", "interpretation",
                       f"{m.group(1).strip()}: {m.group(3)}", parent, ln.page)
            return True
        return False

    def _try_definitions(self, ln: Line) -> bool:
        if DEFINITIONS_HEAD_RE.match(ln.text):
            self.in_definitions = True
            self.current = None
            return True
        if not (self.in_definitions and self.kind == "rules"):
            return False
        text = ln.text.rstrip(":")
        if len(text) > 50 or not TERM_RE.match(text) or len(text.split()) > 6:
            return False
        if not ln.bold and self.current is not None and not self.current.lines:
            return False   # plain-text: two title-ish lines in a row, not a new term
        self._open(ids.def_id(text), "definition", text, None, ln.page)
        return True

    def feed(self, ln: Line) -> None:
        if ln.is_break:
            if self.current is not None and self.current.lines and self.current.lines[-1]:
                self.current.lines.append("")
            return
        if self.pending_rule_title is not None:
            if not self.pending_rule_title.title and len(ln.text) <= 80:
                self.pending_rule_title.title = ln.text
                self.pending_rule_title = None
                return
            self.pending_rule_title = None
        if (self.kind == "guide" and ln.bold
                and (RULE_RE.match(ln.text) or SECTION_RE.match(ln.text))
                and not INTERP_RE.match(ln.text)):
            self.current = None   # a rule heading ends the current interpretation
        handlers = [self._try_interp, self._try_rule, self._try_definitions]
        if not self.in_definitions:
            handlers += [self._try_section, self._try_sub, self._try_subsub]
        for handler in handlers:
            if handler(ln):
                return
        if self.current is not None:
            self.current.add(ln)


def build_nodes(lines: list[Line], kind: str, source: str) -> list[Node]:
    b = _Builder(kind, source, has_bold=any(ln.bold for ln in lines))
    for ln in lines:
        b.feed(ln)
    nodes = [b.nodes[i] for i in b.order]
    if kind == "guide":
        nodes = [n for n in nodes if n.type == "interpretation"]
    return nodes
