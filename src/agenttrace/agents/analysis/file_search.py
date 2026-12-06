"""Find implementation files for a question using lexical evidence and symbol ownership."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePosixPath

_WORD = re.compile(r"[^\W\d]\w*", re.UNICODE)
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def _terms(word: str) -> set[str]:
    full = word.casefold()
    parts = _CAMEL.sub("_", word).casefold().split("_")
    return {term for term in [full, *parts] if len(term) > 1}


def _vocabulary(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for word, frequency in Counter(_WORD.findall(text)).items():
        for term in _terms(word):
            counts[term] += frequency
    return counts


@dataclass
class SearchDocument:
    path: str
    words: Counter[str]
    names: set[str]
    path_words: set[str]

    @classmethod
    def from_source(cls, path: str, body: str, definitions: list[str]) -> SearchDocument:
        return cls(
            path,
            _vocabulary(body),
            {s.casefold() for s in definitions},
            set(_vocabulary(PurePosixPath(path).with_suffix("").as_posix())),
        )


def rank_implementation_files(question: str, documents: list[SearchDocument]) -> list[str]:
    """Rank local files; absent evidence never gains a position from a path tie."""
    terms = _vocabulary(question)
    if not terms or not documents:
        return []
    title = set(_vocabulary(question.splitlines()[0]))
    identifiers = {
        word.casefold() for word in _WORD.findall(question) if "_" in word or _CAMEL.search(word)
    }
    total = len(documents)
    frequency: Counter[str] = Counter()
    matches = []
    for doc in documents:
        found = {t for t in terms if t in doc.words or t in doc.names or t in doc.path_words}
        matches.append(found)
        frequency.update(found)
    lengths = [doc.words.total() for doc in documents]
    average_length = max(1.0, sum(lengths) / total)
    weights = {
        t: math.log1p((total - n + 0.5) / (n + 0.5))
        * (1.0 + (t in title) + (t in identifiers))
        * (1.0 + math.log(terms[t]))
        for t, n in frequency.items()
    }
    scores = {}
    for doc, found, length in zip(documents, matches, lengths, strict=True):
        if not found:
            continue
        # A declaration or module name identifies an owner. Many repeated calls in
        # a consumer file should not outweigh that evidence.
        saturation = 2.0 * (0.25 + 0.75 * length / average_length)
        score = 0.0
        for term in sorted(found):
            count = doc.words[term]
            score += weights[term] * (
                count / (count + saturation)
                + 2.5 * (term in doc.names)
                + 1.5 * (term in doc.path_words)
            )
        parts = set(PurePosixPath(doc.path).parts)
        if parts & {"tests", "test", "docs", "examples", "benchmarks"}:
            score *= 0.55
        scores[doc.path] = score
    return sorted(scores, key=lambda path: (-scores[path], path))
