from ai_caddie.evals.rules_eval import citation_scores, load_gold, match_score, retrieval_recall


def test_match_score():
    assert match_score("17.1d(2)", "17.1d") == 1.0
    assert match_score("17.1", "17.1d") == 0.5
    assert match_score("17", "17.1d") == 0.0
    assert match_score("16.1b", "17.1d") == 0.0
    assert match_score("def:penalty-area", "def:penalty-area") == 1.0


def test_citation_scores():
    p, r = citation_scores(["16.1a(2)", "17.1d", "14.3"], ["16.1a(2)", "17.1d"])
    assert r == 1.0
    assert round(p, 3) == 0.667


def test_retrieval_recall_uses_corpus_granularity():
    corpus = {"16.1a", "17.1d(1)", "17.1d(2)"}
    rec, missing = retrieval_recall(["16.1a(2)", "17.1d"], ["16.1a", "17.1d(2)"], corpus)
    assert rec == 1.0 and missing == []
    rec, missing = retrieval_recall(["16.1a(2)", "17.1d"], ["17.1d(1)"], corpus)
    assert rec == 0.5 and missing == ["16.1a(2)"]


def test_gold_set_is_valid():
    gold = load_gold()
    assert len(gold) >= 100
    assert all(g.expected_ids for g in gold if not g.out_of_scope)
    assert any(g.out_of_scope for g in gold)
