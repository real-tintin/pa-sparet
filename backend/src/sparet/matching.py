"""Suggest whether a typed answer is right. The host always has the final say."""

import re
import unicodedata

from rapidfuzz.distance import OSA


def normalise(text: str) -> str:
    """Lower-case, drop accents (so "Goteborg" equals "Göteborg") and punctuation."""
    text = text.casefold().translate(str.maketrans({"ø": "o", "æ": "a", "ł": "l", "&": " "}))
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def _allowed_typos(word: str) -> int:
    if len(word) < 4 or any(c.isdigit() for c in word):
        return 0
    return 1 if len(word) < 8 else 2


def suggest(given: str, accepted: list[str]) -> bool:
    given = normalise(given)
    if not given:
        return False
    for candidate in filter(None, map(normalise, accepted)):
        if given == candidate:
            return True
        # "Paris, Frankrike" contains the answer "Paris".
        if f" {candidate} " in f" {given} ":
            return True
        if given.replace(" ", "") == candidate.replace(" ", ""):
            return True
        # Digits must agree exactly: 1912 is not a typo of 1921.
        if re.findall(r"\d+", given) != re.findall(r"\d+", candidate):
            continue
        if OSA.distance(given, candidate) <= _allowed_typos(candidate):
            return True
    return False
