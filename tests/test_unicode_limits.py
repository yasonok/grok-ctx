"""More edge cases: unicode and size limits. No network, no real services."""
import pytest

from grok_ctx import context, store

EMPTY = {"docs": [], "memories": []}


@pytest.fixture(autouse=True)
def _clean_cache():
    context.clear_cache()
    yield
    context.clear_cache()


@pytest.mark.parametrize(
    "query",
    ["🐟🐟🐟", "\u200b\u200b", "ＨＬ－０１", "濾" * 2, "a\x00b", "\n\t "],
)
def test_odd_unicode_queries_never_crash_and_respect_the_budget(query):
    text = context.ctx(query, budget=300)
    assert isinstance(text, str)
    assert len(text) <= 300


def test_a_huge_budget_is_clamped_to_the_maximum():
    text = context.ctx("HL-01 濾網", budget=10**9)
    assert len(text) <= context.MAX_BUDGET


def test_a_negative_budget_is_clamped_to_the_minimum():
    text = context.ctx("HL-01 濾網", budget=-5)
    assert len(text) <= context.MIN_BUDGET


def test_a_query_longer_than_the_limit_is_cut_not_rejected():
    text = context.ctx("配送 " * 5000, budget=600)
    assert len(text) <= 600


def test_budget_boundaries_hold_for_every_value_near_the_limits():
    for budget in (context.MIN_BUDGET - 1, context.MIN_BUDGET, context.MIN_BUDGET + 1,
                   context.MAX_BUDGET - 1, context.MAX_BUDGET, context.MAX_BUDGET + 1):
        context.clear_cache()
        out = context.ctx("HL-01 配送 保固", budget=budget)
        assert len(out) <= max(context.MIN_BUDGET, min(budget, context.MAX_BUDGET))


def test_k_limits_the_number_of_hits():
    assert len(store.search("配送 保固 HL-01 EQ-01 濾網", k=1)) <= 1
    assert store.search("配送", k=0) == []


def test_a_corpus_with_emoji_and_chinese_text_round_trips():
    corpus = {
        "docs": [{"doc_id": "d1", "chunk_index": 0, "title": "魚 🐟", "url": "",
                  "text": "孔雀魚的水溫 26 度 🐟", "doc_type": "note"}],
        "memories": [],
    }
    hits = store.search("孔雀魚 水溫", corpus=corpus)
    assert hits and hits[0]["title"] == "魚 🐟"
    assert "🐟" in store.expand("rag:d1#0", corpus=corpus)


def test_a_document_with_null_fields_does_not_crash():
    corpus = {"docs": [{"doc_id": None, "chunk_index": None, "title": None,
                        "url": None, "text": None}], "memories": [{"id": None, "text": None}]}
    assert isinstance(context.ctx("anything 配送", corpus=corpus), str)
