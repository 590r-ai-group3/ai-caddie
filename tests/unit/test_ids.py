from ai_caddie.rules import ids


def test_normalize():
    assert ids.normalize("Rule 17.1D") == "17.1d"
    assert ids.normalize("16.1a(2)") == "16.1a(2)"
    assert ids.normalize("17.1d/2") == "interp:17.1d/2"
    assert ids.normalize("DEF:penalty-area") == "def:penalty-area"


def test_hierarchy():
    assert ids.parent("17.1d(2)") == "17.1d"
    assert ids.parent("17.1d") == "17.1"
    assert ids.parent("17.1") == "17"
    assert ids.parent("17") is None
    assert ids.parent("interp:17.1d/2") == "17.1d"
    assert ids.ancestors("17.1d(2)") == ["17.1d", "17.1", "17"]
    assert ids.is_descendant_or_self("17.1d(2)", "17.1")
    assert not ids.is_descendant_or_self("17.1", "17.1d")


def test_resolve_to_corpus_granularity():
    corpus = {"16.1a", "16.1b", "17.1d(1)", "17.1d(2)"}
    assert ids.resolve("16.1a(2)", corpus) == "16.1a"     # not split further: trim
    assert ids.resolve("17.1d", corpus) == "17.1d"        # covered by its children
    assert ids.resolve("25.1", corpus) is None


def test_find_refs():
    text = "See Rule 16.1a(2) and 17.1d, also Interpretation 17.1d/2 and Rule 14."
    assert ids.find_refs(text) == ["interp:17.1d/2", "16.1a(2)", "14", "17.1d"]
