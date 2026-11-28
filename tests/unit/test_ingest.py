from ai_caddie.rules.ingest.validate import validate


def test_structure_hierarchy(nodes):
    by_id = {n.id: n for n in nodes}
    # table-of-contents lines were not mistaken for headings
    assert by_id["1"].title.startswith("The Game")
    assert by_id["16.1a(2)"].title == "No Relief When Ball in Penalty Area"
    assert by_id["16.1a(2)"].parent_id == "16.1a"
    assert by_id["17.1d(3)"].title == "Lateral Relief (Red Penalty Area Only)"
    assert "two club-lengths" in by_id["17.1d(3)"].text


def test_definitions_and_interpretations(nodes):
    by_id = {n.id: n for n in nodes}
    assert by_id["def:penalty-area"].type == "definition"
    assert by_id["def:club-length"].title == "Club-Length"
    assert by_id["interp:17.1d/2"].parent_id == "17.1d"
    assert by_id["interp:def:penalty-area/1"].parent_id == "def:penalty-area"
    # guide documents contribute interpretations only
    assert all(n.type == "interpretation" for n in nodes if n.source == "guide_sample.md")


def test_chunk_metadata(chunks):
    c = next(c for c in chunks if c.id == "16.1a(2)")
    assert c.breadcrumb.startswith("Rule 16 (Relief From Abnormal Course Conditions)")
    assert "def:penalty-area" in c.defined_terms
    assert "17" in c.cross_refs
    lateral = next(c for c in chunks if c.id == "17.1d(3)")
    assert "def:club-length" in lateral.defined_terms   # italic plural matched


def test_validate_reports_gaps(chunks):
    report = validate(chunks)
    assert 2 in report.missing_rules
    assert "14.3" in report.cross_refs_unresolved
    assert not report.ok


def test_long_nodes_split(nodes):
    from ai_caddie.rules.ingest.chunk import build_chunks
    small = build_chunks(nodes, "test", max_chars=60)
    assert any("#" in c.id for c in small)
    assert all(c.node_id in {n.id for n in nodes} for c in small)
