"""Recalculate the published comparisons from per-case results without a key or network."""

import hashlib
import itertools
import json
from collections import Counter
from math import comb, isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "report-only-first-read/function-search"


def load(path):
    return json.loads(path.read_text())


def main():
    search = load(ROOT / "repoqa/function-functionlock.json")
    agent = load(ROOT / "repoqa/functionagent-results.json")
    for dataset in (agent, search):
        rows = dataset["records"]
        assert len(rows) == len({r["id"] for r in rows}) == len({r["repo"] for r in rows}) == 48
    assert {r["id"] for r in search["records"]}.isdisjoint(r["id"] for r in agent["records"])
    spans = {
        method: sum(r["scores"][method]["span"] for r in search["records"])
        for method in search["summary"]
    }
    for method, count in spans.items():
        assert isclose(count / len(search["records"]), search["summary"][method]["span"])
    pairs = Counter(
        (r["scores"]["new"]["grounded_function"], r["scores"]["aider"]["grounded_function"])
        for r in agent["records"]
    )
    wins, losses = pairs[True, False], pairs[False, True]
    discordant = wins + losses
    exact_p = min(
        1, 2 * sum(comb(discordant, i) for i in range(min(wins, losses) + 1)) / 2**discordant
    )
    assert isclose(exact_p, agent["paired_p"])
    correct = (pairs[True, True] + wins, pairs[True, True] + losses)
    assert correct == tuple(agent["totals"][m]["grounded_function"] for m in ("new", "aider"))

    scored = load(REPORT / "paired-results.json")
    trace = load(REPORT / "miss-traces.json")
    audited = load(REPORT / "run-audit.json")["reports"]
    totals = Counter()
    gaps = Counter()
    differences = []
    for repo, arms in audited.items():
        for arm, meta in arms.items():
            folder = REPORT / "reports" / repo / arm
            digest = hashlib.sha256((folder / "report.md").read_bytes()).hexdigest()
            evidence = trace[f"{repo}-{arm}"]
            assert (
                digest
                == meta["report_sha256"]
                == load(folder / "reader.json")["report_hash"]
                == evidence["report_sha256"]
            )
            assert meta["sections"] == 11 and meta["areas"] == 8
        if repo not in scored["records"]:
            assert repo in scored["excluded"] and len(arms) == 1
            continue
        assert arms["file"]["source_hash"] == arms["current"]["source_hash"]
        marks = scored["records"][repo]
        for arm, row in marks.items():
            misses = {
                f"{prefix}{i}"
                for prefix, col in [("topic", "topics"), ("anchor", "anchors")]
                for i, passed in enumerate(row[col], 1)
                if not passed
            }
            if not row["next_file"]:
                misses.add("next_file")
            review = trace[f"{repo}-{arm}"]["misses"]
            assert misses == set(review)
            gaps.update(review.values())
            totals[arm] += sum(row["topics"])
        differences.append(sum(marks["current"]["topics"]) - sum(marks["file"]["topics"]))
    signed = [
        sum(s * d for s, d in zip(signs, differences, strict=True))
        for signs in itertools.product((-1, 1), repeat=len(differences))
    ]
    paired_p = sum(abs(v) >= abs(sum(differences)) for v in signed) / len(signed)
    assert isclose(paired_p, scored["paired_p"])
    print("Source span hits:", spans)
    print("Grounded function answers (AgentTrace, Aider):", correct, "paired p", exact_p)
    print("Report topic answers:", dict(totals), "paired p", paired_p)
    print("Reviewed missed endpoints:", sum(gaps.values()), dict(gaps))


if __name__ == "__main__":
    main()
