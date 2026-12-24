"""Reciprocal rank fusion, shared by the search over passages and the search over notes."""


def fuse(lists: list[list[str]], k: int = 60) -> dict[str, float]:
    """ID to score, best first. An item gets 1 / (k + rank) from each list. Ranks, because the scores have different scales."""
    score: dict[str, float] = {}
    for ids in lists:
        for rank, i in enumerate(ids, 1):
            score[i] = score.get(i, 0) + 1 / (k + rank)
    return dict(sorted(score.items(), key=lambda x: -x[1]))
