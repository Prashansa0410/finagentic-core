"""Pure-Python BM25Okapi sparse retriever and ranking evaluation metrics."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Sequence, Tuple

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> List[str]:
    """Lowercase alphanumeric tokenizer suitable for BM25 indexing."""
    return _TOKEN_RE.findall(text.lower())


def recall_at_k(ranked_ids: Sequence[int], gold_id: int, k: int) -> float:
    """Return 1.0 if ``gold_id`` appears within the top ``k`` ranked items, else 0.0."""
    return 1.0 if gold_id in ranked_ids[:k] else 0.0


def mrr_score(ranked_ids: Sequence[int], gold_id: int) -> float:
    """Return Mean Reciprocal Rank contribution for a single query."""
    for rank, doc_id in enumerate(ranked_ids, start=1):
        if doc_id == gold_id:
            return 1.0 / rank
    return 0.0


class BM25Retriever:
    """Okapi BM25 sparse retriever supporting configurable ``k1`` and ``b`` hyperparameters."""

    def __init__(self, documents: Sequence[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.documents = list(documents)
        self.k1 = k1
        self.b = b
        tokenized = [tokenize(doc) for doc in self.documents]
        self.doc_len = [len(doc) for doc in tokenized]
        self.avgdl = sum(self.doc_len) / max(1, len(tokenized))
        self.doc_freqs: List[Counter[str]] = []
        self.idf: Dict[str, float] = {}

        for doc in tokenized:
            freqs = Counter(doc)
            self.doc_freqs.append(freqs)
            for term in freqs:
                self.idf[term] = self.idf.get(term, 0) + 1

        n_docs = len(tokenized)
        for term, df in self.idf.items():
            self.idf[term] = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)

    def get_scores(self, query: str) -> List[float]:
        """Compute BM25 relevance scores across the indexed corpus."""
        scores = [0.0] * len(self.documents)
        for term in tokenize(query):
            idf = self.idf.get(term)
            if idf is None:
                continue
            for idx, freqs in enumerate(self.doc_freqs):
                tf = freqs.get(term, 0)
                if tf == 0:
                    continue
                denom = tf + self.k1 * (1.0 - self.b + self.b * (self.doc_len[idx] / max(self.avgdl, 1e-9)))
                scores[idx] += idf * (tf * (self.k1 + 1.0)) / denom
        return scores

    def rank(self, query: str, top_k: int = 5) -> List[Tuple[int, float]]:
        """Return the top ``top_k`` ``(doc_index, score)`` pairs sorted descending."""
        scores = self.get_scores(query)
        indexed = sorted(enumerate(scores), key=lambda pair: pair[1], reverse=True)
        return indexed[:top_k]
