"""Reciprocal Rank Fusion (RRF) for combining sparse and dense retrieval lists."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Sequence, Tuple, TypeVar

T = TypeVar("T")


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[T]],
    k: int = 60,
    top_n: int = 10,
) -> List[Tuple[T, float]]:
    """Fuse multiple ranked item lists via Reciprocal Rank Fusion: ``sum(1 / (k + rank))``."""
    fused_scores: Dict[T, float] = defaultdict(float)
    for ranking in ranked_lists:
        for rank, item in enumerate(ranking, start=1):
            fused_scores[item] += 1.0 / (k + rank)

    ordered = sorted(fused_scores.items(), key=lambda pair: pair[1], reverse=True)
    return ordered[:top_n]
