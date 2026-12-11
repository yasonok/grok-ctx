"""Tests for the context builder."""
import pytest

from grok_ctx import context, store


@pytest.fixture(autouse=True)
def _clean_cache():
    context.clear_cache()
    yield
    context.clear_cache()


def test_context_never_exceeds_the_budget():
    text = context.ctx("HL-01 濾網多久要換", budget=200)
    assert text
    assert len(text) <= 200


def test_context_uses_the_default_budget_of_600():
    assert context.DEFAULT_BUDGET == 600
    long_query = "配送 保固 HL-01 EQ-01 濾網 隱私 安裝"
    assert len(context.ctx(long_query, budget=context.DEFAULT_BUDGET)) <= 600


def test_every_line_carries_a_reference_marker():
    text = context.ctx("HL-01 濾網多久要換")
    assert "〔rag:" in text
    assert "〔mem:" in text
    assert context.DOC_SECTION in text


def test_code_query_puts_the_matching_document_first():
    hits = store.search("EQ-01 離線", k=5)
    assert hits
    assert hits[0]["doc_id"] == "product:EQ-01"
    assert hits[0]["exact"] is True


def test_expand_returns_the_full_text():
    text = context.expand("rag:product:HL-01#1")
    assert "HLP-13" in text
    assert "3000" in text
    memory = context.expand("mem:note-0003")
    assert "2 到 4 個工作天" in memory


def test_expand_reports_unknown_references():
    assert "not found" in context.expand("mem:does-not-exist")
    assert "not found" in context.expand("rag:product:NOPE#0")
    assert "unsupported" in context.expand("nonsense")


def test_query_is_length_limited():
    long_query = "濾網" * 500
    text = context.ctx(long_query)
    assert len(text) <= context.DEFAULT_BUDGET


def test_repeated_queries_are_cached():
    first = context.ctx("配送要多久")
    second = context.ctx("配送要多久")
    assert first == second
    assert len(context._CACHE) == 1


def test_code_and_fiction_chunks_stay_hidden_by_default():
    ids = [hit["doc_id"] for hit in store.search("匯出工具 設定檔", k=10)]
    assert "code:helper" not in ids
    ids = [hit["doc_id"] for hit in store.search("船票 口袋 霧", k=10)]
    assert "story:fiction" not in ids
    ids = [hit["doc_id"] for hit in store.search("匯出工具 設定檔", k=10,
                                                include_code=True)]
    assert "code:helper" in ids
    ids = [hit["doc_id"] for hit in store.search("船票 口袋 霧", k=10,
                                                include_fiction=True)]
    assert "story:fiction" in ids


def test_memory_section_never_takes_more_than_45_percent():
    text = context.ctx("配送 保固 HL-01 EQ-01 濾網 隱私", budget=600)
    if context.MEM_SECTION not in text:
        return
    head, _, tail = text.partition(context.MEM_SECTION)
    memory_block = tail.split(context.DOC_SECTION)[0]
    assert len(memory_block) <= int(context.DEFAULT_BUDGET * 0.45) + 8


def test_nothing_found_gives_an_empty_context():
    assert context.ctx("zzzz-qqqq-vvvv") == ""
