"""Select line-numbered evidence from already ranked source files."""

from __future__ import annotations

import math
from collections import Counter

from agenttrace.agents.analysis.file_search import _vocabulary


def search_evidence_sections(
    question: str, sources: list[tuple[str, str]]
) -> tuple[str, list[str]]:
    query = _vocabulary(question)
    sections: list[str] = []
    for path, source in sources:
        lines = source.splitlines()
        matches = [query.keys() & _vocabulary(line).keys() for line in lines]
        frequency = Counter(term for terms in matches for term in terms)
        weights = {
            term: math.log1p(len(lines) / count) * (1 + math.log(query[term]))
            for term, count in frequency.items()
        }
        # Require local concentration of distinctive query words. Two separated
        # windows can expose both a declaration and its behavior.
        scores = [sum(weights[t] for t in sorted(terms)) for terms in matches]
        chosen: list[int] = []
        for index in sorted(range(len(lines)), key=lambda i: -scores[i]):
            if not scores[index]:
                break
            if all(abs(index - previous) > 7 for previous in chosen):
                chosen.append(index)
                if len(chosen) == 2:
                    break
        indices = sorted({i for n in chosen for i in range(max(0, n - 2), min(len(lines), n + 4))})
        if indices:
            sections.append(path + "\n" + "\n".join(f"{i + 1}: {lines[i][:160]}" for i in indices))
    return "\n".join(path for path, _ in sources), sections


def render_search_evidence(question: str, sources: list[tuple[str, str]]) -> str:
    paths, sections = search_evidence_sections(question, sources)
    return "\n\n".join([paths, *sections])
