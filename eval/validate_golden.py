"""Sanity-check golden.json against the reference texts.

Run:  python eval/validate_golden.py

Checks:
  * every case's answer is exactly its claim texts joined by single spaces
  * labels and overall labels come from the allowed sets
  * claims labelled SUPPORTED / PARTIAL / CONTRADICTED cite evidence
  * every evidence quote appears verbatim in the case's reference document
  * the overall label follows the claim labels (rule below)
Prints label and tag counts at the end. Exits 1 on any problem.
"""

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEEDS_EVIDENCE = {"SUPPORTED", "PARTIAL", "CONTRADICTED"}


def expected_overall(labels):
    """GROUNDED: every real claim SUPPORTED.
    UNGROUNDED: any CONTRADICTED, or nothing SUPPORTED/PARTIAL.
    PARTIALLY_GROUNDED: everything else.
    OFF_TOPIC is set by hand and checked separately."""
    real = [l for l in labels if l != "NO_CLAIM"]
    if real and all(l == "SUPPORTED" for l in real):
        return "GROUNDED"
    if "CONTRADICTED" in real or not any(l in ("SUPPORTED", "PARTIAL") for l in real):
        return "UNGROUNDED"
    return "PARTIALLY_GROUNDED"


def main():
    data = json.loads((HERE / "golden.json").read_text(encoding="utf-8"))
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))["documents"]
    refs = {doc: (HERE / meta["file"]).read_text(encoding="utf-8") for doc, meta in sources.items()}
    labels_ok, overall_ok = set(data["labels"]), set(data["overall_labels"])

    problems, seen = [], set()
    label_count, tag_count, overall_count = Counter(), Counter(), Counter()

    for case in data["cases"]:
        cid = case["id"]
        if cid in seen:
            problems.append(f"{cid}: duplicate id")
        seen.add(cid)
        ref = refs.get(case["doc"])
        if ref is None:
            problems.append(f"{cid}: unknown doc {case['doc']!r}")
            continue

        joined = " ".join(c["text"] for c in case["claims"])
        if joined != case["answer"]:
            problems.append(f"{cid}: answer is not the claims joined by spaces")

        for i, claim in enumerate(case["claims"], 1):
            label = claim["label"]
            label_count[label] += 1
            tag_count.update(claim.get("tags", []))
            if label not in labels_ok:
                problems.append(f"{cid} claim {i}: bad label {label!r}")
            if label in NEEDS_EVIDENCE and not claim["evidence"]:
                problems.append(f"{cid} claim {i}: {label} needs evidence")
            for quote in claim["evidence"]:
                if quote not in ref:
                    problems.append(f"{cid} claim {i}: evidence not found verbatim: {quote[:60]!r}")

        for fact in case.get("required_facts", []):
            if fact["evidence"] not in ref:
                problems.append(f"{cid}: required-fact evidence not found: {fact['evidence'][:60]!r}")

        overall = case["overall"]
        overall_count[overall] += 1
        if overall not in overall_ok:
            problems.append(f"{cid}: bad overall {overall!r}")
        elif overall == "OFF_TOPIC":
            if any(c["label"] != "UNSUPPORTED" or "off_topic" not in c["tags"] for c in case["claims"]):
                problems.append(f"{cid}: OFF_TOPIC case must have only off_topic UNSUPPORTED claims")
        else:
            want = expected_overall([c["label"] for c in case["claims"]])
            if want != overall:
                problems.append(f"{cid}: overall is {overall} but the claim labels give {want}")

    print(f"{len(data['cases'])} cases, {sum(label_count.values())} claims, {len(refs)} reference docs")
    print("claim labels :", dict(label_count.most_common()))
    print("overall      :", dict(overall_count.most_common()))
    print("tags         :", dict(tag_count.most_common()))
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("\nOK: all checks passed")


if __name__ == "__main__":
    main()
