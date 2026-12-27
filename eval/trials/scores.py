"""How much of a known text a parser found. Apart from the trials, which load Docling."""
import re
from collections import Counter


def words(text: str) -> Counter:
    return Counter(re.findall(r"[\w.%/-]*\w", text.lower()))


def overlap(gold: Counter, got: Counter) -> float:
    return sum((gold & got).values()) / max(1, sum(gold.values()))
