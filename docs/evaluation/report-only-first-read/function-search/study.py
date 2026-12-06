"""Prepare fixed manifests, run missing pairs, blind the evidence for grading, and score."""

import argparse
import itertools
import random
import secrets
import subprocess
import sys

from common import HERE, SNAPSHOTS, TOPICS, WORK, checksum, read, write


def prepare():
    WORK.mkdir(exist_ok=True, parents=True)
    cases = read(HERE.parent / "rubric.json")["cases"]
    write(WORK / "snapshots.json", {r["key"]: {k: r[k] for k in ("repo", "sha")} for r in cases})
    rng = random.Random(219)
    jobs = []
    for key in ("crew", "aider", "openhands", "browser", "dify"):
        arms = ["file", "current"]
        rng.shuffle(arms)
        jobs.extend((key, arm) for arm in arms)
    write(WORK / "jobs.json", jobs)
    return jobs


def run():
    from common import MODEL
    from openai import OpenAI

    from agenttrace.config import get_settings

    # Authenticate before reserving or generating any report.
    client = OpenAI(
        api_key=get_settings().openai_api_key, base_url="https://api.openai.com/v1", max_retries=0
    )
    client.models.retrieve(MODEL)
    for key, arm in prepare():
        folder = WORK / (key + "-" + arm)
        for script, artifact in [("generate.py", "run.json"), ("reader.py", "reader.json")]:
            if (folder / artifact).exists():
                continue
            with (WORK / (key + "-" + arm + ".log")).open("a") as log:
                subprocess.run(
                    [sys.executable, HERE / script, key, arm], stdout=log, stderr=log, check=True
                )


def blind(*, completed_pairs_only=False):
    jobs = prepare()
    folder = WORK / "grading"
    folder.mkdir(exist_ok=True)
    mapping = WORK / "private-arm-map.json"
    if not mapping.exists():
        write(mapping, {secrets.token_hex(6): job for job in jobs})
    rubric = {r["key"]: r for r in read(HERE.parent / "rubric.json")["cases"]}
    for ident, (key, arm) in sorted(read(mapping).items()):
        if completed_pairs_only and not all(
            (WORK / (key + "-" + a) / "reader.json").is_file() for a in ("current", "file")
        ):
            continue
        source = WORK / (key + "-" + arm)
        text = (source / "report.md").read_text()
        response = read(source / "reader.json")
        assert checksum(text) == response["report_hash"]
        answer = response["answer"]
        for item in answer["topics"]:
            q = item.get("quote") or ""
            item["verbatim"] = bool(q.strip() and q in text)
        write(
            folder / (ident + ".json"),
            dict(key=key, questions=TOPICS, issue=rubric[key], answer=answer),
        )
        (folder / (ident + ".md")).write_text(text)


def score(*, completed_pairs_only=False):
    mapping = read(WORK / "private-arm-map.json")
    marks = read(WORK / "blind-grades.json")
    assert len(mapping) == 10
    expected_pairs = {key for key, _ in mapping.values()}
    if completed_pairs_only:
        included = {
            key
            for key in expected_pairs
            if all(
                (WORK / (key + "-" + arm) / "reader.json").is_file() for arm in ("file", "current")
            )
        }
        mapping = {ident: (key, arm) for ident, (key, arm) in mapping.items() if key in included}
    assert mapping and set(marks) == set(mapping)
    records = {}
    for ident, (key, arm) in mapping.items():
        row = marks[ident]
        topics = row["topics"]
        anchors = row["anchors"]
        assert len(topics) == 8 and len(anchors) == 3
        assert all(type(x) is bool for x in topics + anchors + [row["next_file"]])
        graded = read(WORK / "grading" / (ident + ".json"))
        report = (WORK / "grading" / (ident + ".md")).read_text()
        answer = graded["answer"]
        for passed, item in zip(topics, answer["topics"], strict=True):
            if passed:
                path = item["path"]
                root = (SNAPSHOTS / key).resolve()
                target = (root / path).resolve()
                assert item["verbatim"] and path and path in report
                assert target.is_relative_to(root) and target.is_file()
        if row["next_file"]:
            assert answer["next_file"] in graded["issue"]["next_files"]
            assert (
                answer["next_file"] in report
                and answer["file_quote"]
                and answer["file_quote"] in report
            )
        if any(anchors):
            assert any(s.get("quote") and s["quote"] in report for s in answer["steps"])
        records.setdefault(key, {})[arm] = row
    deltas = [sum(r["current"]["topics"]) - sum(r["file"]["topics"]) for r in records.values()]
    p = sum(
        abs(sum(a * b for a, b in zip(signs, deltas))) >= abs(sum(deltas))
        for signs in itertools.product([-1, 1], repeat=len(deltas))
    ) / 2 ** len(deltas)
    write(
        HERE / "paired-results.json",
        dict(
            differences=deltas,
            paired_p=p,
            excluded=sorted(expected_pairs - set(records)),
            records=records,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run", "blind", "score"))
    parser.add_argument(
        "--completed-pairs-only",
        action="store_true",
        help="Prepare grading packets as complete pairs arrive",
    )
    args = parser.parse_args()
    if args.action == "blind":
        blind(completed_pairs_only=args.completed_pairs_only)
    elif args.action == "score":
        score(completed_pairs_only=args.completed_pairs_only)
    else:
        {"prepare": prepare, "run": run}[args.action]()
