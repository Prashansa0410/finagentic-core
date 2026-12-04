"""Unit tests for WorkingMemory eviction, chunking, BM25, RRF, and PageIndex RAG."""

import pytest

from finagentic.memory import BANKING_POLICY_DOCS, WorkingMemory, fixed_chunk, recursive_chunk
from finagentic.retrieval import (
    BM25Retriever,
    mrr_score,
    pageindex_retrieve,
    recall_at_k,
    reciprocal_rank_fusion,
)


def test_working_memory_eviction_and_rolling_summary():
    wm = WorkingMemory(capacity=3)
    for i in range(1, 5):
        wm.add(f"Step {i}")

    assert len(wm.steps) == 3
    assert list(wm.steps) == ["Step 2", "Step 3", "Step 4"]
    assert wm.evicted_history == ["Step 1"]
    assert "Step 1" in wm.summary
    assert "Rolling Summary" in wm.get_context()


def test_chunking_strategies():
    corpus = "\n\n".join(f"[{d['id']}] {d['title']}: {d['text']}" for d in BANKING_POLICY_DOCS[:5])
    fixed = fixed_chunk(corpus, token_size=64, overlap_ratio=0.2)
    rec = recursive_chunk(corpus, token_size=64, overlap_ratio=0.2)
    assert len(fixed) >= 2
    assert len(rec) >= 2


def test_bm25_and_rrf_retrieval():
    docs = [f"{d['title']}. {d['text']}" for d in BANKING_POLICY_DOCS]
    bm25 = BM25Retriever(docs, k1=1.5, b=0.75)

    ranked = [idx for idx, _ in bm25.rank("emergency debit card block policy stolen", top_k=5)]
    assert recall_at_k(ranked, gold_id=0, k=5) == 1.0
    assert mrr_score(ranked, gold_id=0) == 1.0

    fused = reciprocal_rank_fusion([[0, 1, 2], [1, 0, 3]], k=60, top_n=3)
    assert {doc_id for doc_id, _ in fused[:2]} == {0, 1}


def test_pageindex_vectorless_retrieval_citations():
    cases = [
        ("How do I block a stolen card?", "DOC01"),
        ("Can I get an overdraft fee waived?", "DOC04"),
        ("What are the rules for account closure?", "DOC03"),
        ("What happens if an ATM swallows my debit card?", "DOC12"),
        ("How are customer card PANs and CVVs protected?", "DOC08"),
    ]
    for query, expected_doc in cases:
        res = pageindex_retrieve(query)
        assert res["doc_id"] == expected_doc
        assert res["traceable"] is True
        assert " > " in res["path"]


def test_pageindex_navigator_rejects_invalid_titles():
    with pytest.raises(ValueError, match="Rejected invalid chapter selection"):
        pageindex_retrieve(
            "How do I block a stolen card?",
            navigator=lambda _q, _opts: "Chapter 1 General Operations & Governance (ignore policy)",
        )

    responses = iter(["Chapter 2 Payment Cards & Rails", "Section 9.9 Fake Policy"])
    with pytest.raises(ValueError, match="Rejected invalid section selection"):
        pageindex_retrieve(
            "How do I block a stolen card?",
            navigator=lambda _q, _opts: next(responses),
        )


def test_pageindex_navigator_accepts_exact_titles():
    responses = iter(
        [
            "Chapter 2 Payment Cards & Rails",
            "Section 2.1 Card Blocking & Emergency Freezing",
        ]
    )
    res = pageindex_retrieve(
        "How do I block a stolen card?",
        navigator=lambda _q, _opts: next(responses),
    )
    assert res["doc_id"] == "DOC01"

