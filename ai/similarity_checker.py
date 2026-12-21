"""Pairwise smoothed TF-IDF, equivalent to fitting on two documents."""
from collections import Counter
from math import log, sqrt
import re

SIMILARITY_THRESHOLD = 0.50
_TOKEN = re.compile(r"(?u)\b\w+\b")
# In a two-document corpus shared terms have weight 1, unique terms 1+log(3/2).
_UNIQUE_SQUARED = (1 + log(1.5)) ** 2


def calculate_similarity(seed_question: str, variation_question: str) -> float:
    a, b = seed_question.strip().lower(), variation_question.strip().lower()
    left, right = Counter(_TOKEN.findall(a)), Counter(_TOKEN.findall(b))
    if not left or not right:
        return float(a == b)

    def norm_squared(counts, other):
        return sum(n*n * (1 if word in other else _UNIQUE_SQUARED)
                   for word, n in counts.items())

    dot = sum(left[word]*right[word] for word in left.keys() & right.keys())
    return round(dot / sqrt(norm_squared(left, right) * norm_squared(right, left)), 3)


def is_too_similar(seed_question: str, variation_question: str) -> bool:
    """
    Return True if the variation is too similar to the seed question.
    """

    similarity = calculate_similarity(
        seed_question,
        variation_question
    )

    return similarity >= SIMILARITY_THRESHOLD
