"""PageIndex-style vectorless hierarchical policy tree retrieval."""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

from finagentic.memory.knowledge_base import BANKING_POLICY_DOCS
from finagentic.retrieval.bm25 import tokenize


def build_default_policy_tree(
    docs: List[Dict[str, str]] = BANKING_POLICY_DOCS,
) -> Dict[str, Any]:
    """Construct a navigable hierarchical chapter/section tree over retail banking policies."""
    by_id = {doc["id"]: doc for doc in docs}
    return {
        "title": "Retail Banking Policy Operations Manual",
        "children": [
            {
                "title": "Chapter 1 General Operations & Governance",
                "description": "General customer service guidelines, identity authentication, OTP, and PII data masking.",
                "children": [
                    {
                        "title": "Section 1.1 General Authentication",
                        "doc_id": "DOC02",
                        "text": by_id["DOC02"]["text"],
                    },
                    {
                        "title": "Section 1.2 PII Protection & Data Governance",
                        "doc_id": "DOC08",
                        "text": by_id["DOC08"]["text"],
                    },
                ],
            },
            {
                "title": "Chapter 2 Payment Cards & Rails",
                "description": "Debit card emergency freezing, blocking, replacement dispatch, and ATM card capture.",
                "children": [
                    {
                        "title": "Section 2.1 Card Blocking & Emergency Freezing",
                        "doc_id": "DOC01",
                        "text": by_id["DOC01"]["text"],
                    },
                    {
                        "title": "Section 2.2 Card Replacement Dispatch",
                        "doc_id": "DOC11",
                        "text": by_id["DOC11"]["text"],
                    },
                    {
                        "title": "Section 2.3 ATM Card Capture & Swallowing",
                        "doc_id": "DOC12",
                        "text": by_id["DOC12"]["text"],
                    },
                ],
            },
            {
                "title": "Chapter 3 Fees, Disputed Charges & Overdrafts",
                "description": "Overdraft courtesy fee waivers and fraud dispute chargeback protocols.",
                "children": [
                    {
                        "title": "Section 3.1 Overdraft Fee Waiver Policy",
                        "doc_id": "DOC04",
                        "text": by_id["DOC04"]["text"],
                    },
                    {
                        "title": "Section 3.2 Transaction Dispute & Chargebacks",
                        "doc_id": "DOC05",
                        "text": by_id["DOC05"]["text"],
                    },
                ],
            },
            {
                "title": "Chapter 4 Account Lifecycle & Invariants",
                "description": "Account termination, closure invariants, joint authority, and supervisor sign-off.",
                "children": [
                    {
                        "title": "Section 4.1 Account Termination & Closure",
                        "doc_id": "DOC03",
                        "text": by_id["DOC03"]["text"],
                    },
                    {
                        "title": "Section 4.2 Joint Account Authority",
                        "doc_id": "DOC16",
                        "text": by_id["DOC16"]["text"],
                    },
                ],
            },
        ],
    }


def _lexical_overlap_score(query_tokens: set[str], text: str) -> int:
    return len(query_tokens & set(tokenize(text)))


def pageindex_retrieve(
    query: str,
    tree: Optional[Dict[str, Any]] = None,
    navigator: Optional[Callable[[str, List[str]], str]] = None,
) -> Dict[str, Any]:
    """Traverse the hierarchical policy tree (Chapter -> Section) and return a traceable citation.

    When ``navigator`` is omitted, uses deterministic token-overlap navigation so the
    retriever operates offline without embeddings or chunking.
    """
    policy_tree = tree or build_default_policy_tree()
    t0 = time.perf_counter()
    chapters = policy_tree["children"]
    query_tokens = set(tokenize(query))

    if navigator is not None:
        ch_titles = [ch["title"] for ch in chapters]
        chosen_ch_raw = navigator(query, ch_titles)
        if not isinstance(chosen_ch_raw, str):
            raise ValueError("Navigator chapter selection must be a string.")
        chosen_ch_title = chosen_ch_raw.strip()
        selected_chapter = next(
            (ch for ch in chapters if ch["title"] == chosen_ch_title),
            None,
        )
        if selected_chapter is None:
            raise ValueError(
                f"Rejected invalid chapter selection from navigator: {chosen_ch_title!r}. "
                f"Valid chapters: {ch_titles}"
            )
        sec_titles = [sec["title"] for sec in selected_chapter["children"]]
        chosen_sec_raw = navigator(query, sec_titles)
        if not isinstance(chosen_sec_raw, str):
            raise ValueError("Navigator section selection must be a string.")
        chosen_sec_title = chosen_sec_raw.strip()
        selected_section = next(
            (sec for sec in selected_chapter["children"] if sec["title"] == chosen_sec_title),
            None,
        )
        if selected_section is None:
            raise ValueError(
                f"Rejected invalid section selection from navigator: {chosen_sec_title!r}. "
                f"Valid sections: {sec_titles}"
            )
    else:
        selected_chapter = max(
            chapters,
            key=lambda ch: _lexical_overlap_score(
                query_tokens,
                f"{ch['title']} {ch.get('description', '')} "
                + " ".join(f"{s['title']} {s['text']}" for s in ch["children"]),
            ),
        )
        selected_section = max(
            selected_chapter["children"],
            key=lambda sec: _lexical_overlap_score(query_tokens, f"{sec['title']} {sec['text']}"),
        )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "path": f"{selected_chapter['title']} > {selected_section['title']}",
        "doc_id": selected_section["doc_id"],
        "text": selected_section["text"],
        "latency_ms": latency_ms,
        "traceable": True,
    }
