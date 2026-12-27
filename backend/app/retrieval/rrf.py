from collections import defaultdict


def reciprocal_rank_fusion(
    rankings: list[list[dict]],
    k: int = 60,
    top_k: int = 5,
) -> list[dict]:
    if k < 0:
        raise ValueError("k must be non-negative")

    scores: dict[str, float] = defaultdict(float)
    chunks: dict[str, dict] = {}
    sources: dict[str, set[str]] = defaultdict(set)

    for ranking_index, ranking in enumerate(rankings):
        for rank, result in enumerate(ranking, start=1):
            chunk_id = result["chunk_id"]
            scores[chunk_id] += 1.0 / (k + rank)
            chunks.setdefault(chunk_id, result)
            sources[chunk_id].add(f"ranking_{ranking_index}")

    fused = [
        {
            **chunks[chunk_id],
            "rrf_score": score,
            "source_rankings": sorted(sources[chunk_id]),
        }
        for chunk_id, score in scores.items()
    ]
    fused.sort(key=lambda item: (-item["rrf_score"], item["chunk_id"]))
    return fused[:top_k]
