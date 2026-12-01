"""Benchmark the normal answer entry point on the hand-labelled set."""
import argparse
import json
import math
from collections import Counter, defaultdict, deque
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter

from checker import DEFAULT_TOP_K, Policy, check
from model_backend import MODEL_DEFAULTS, load_verifier

HERE = Path(__file__).resolve().parent
LABELS = ("SUPPORTED", "CONTRADICTED", "UNSUPPORTED")
# The annotation explicitly allows either label for the quart-bag count.
ALTERNATE_LABELS = {"tsa-02:2": "CONTRADICTED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["exact", *MODEL_DEFAULTS], default="exact")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--support-threshold", type=float)
    parser.add_argument("--contradiction-threshold", type=float, default=0.8)
    parser.add_argument("--output", type=Path, help="Write the full report as JSON")
    args = parser.parse_args()

    data = json.loads((HERE / "golden.json").read_text(encoding="utf-8"))
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))["documents"]
    refs = {
        doc: (HERE / meta["file"]).read_text(encoding="utf-8")
        for doc, meta in sources.items()
    }
    policies = {doc: Policy.from_text(reference) for doc, reference in refs.items()}
    threshold = args.support_threshold
    if threshold is None:
        threshold = MODEL_DEFAULTS.get(args.model, 0.8)
    load_started = perf_counter()
    verifier = load_verifier(args.model) if args.model != "exact" else None
    startup_seconds = perf_counter() - load_started
    counts = Counter()
    confusion = defaultdict(Counter)
    tags = defaultdict(Counter)
    rows = []
    check_options = {
        "verifier": verifier,
        "top_k": args.top_k,
        "support_threshold": threshold,
        "contradiction_threshold": args.contradiction_threshold,
    }
    first = data["cases"][0]
    check(refs[first["doc"]], first["answer"], **check_options)
    answer_latencies_ms = {}
    started = perf_counter()
    for case in data["cases"]:
        answer_started = perf_counter()
        predictions = check(refs[case["doc"]], case["answer"], **check_options)
        answer_latencies_ms[case["id"]] = (perf_counter() - answer_started) * 1000
        by_claim = defaultdict(deque)
        for prediction in predictions:
            by_claim[prediction.claim].append(prediction)
        for i, claim in enumerate(case["claims"], start=1):
            counts["total_entries"] += 1
            matches = by_claim[claim["text"]]
            prediction = matches.popleft() if matches else None
            original = claim["label"]
            if original == "NO_CLAIM":
                counts["ignored_pleasantries"] += 1
                continue
            expected = "UNSUPPORTED" if original == "PARTIAL" else original
            actual = prediction.verdict if prediction else "UNALIGNED"
            identifier = f"{case['id']}:{i}"
            acceptable = {expected, ALTERNATE_LABELS.get(identifier, expected)}
            correct = actual == expected
            counts["claims"] += 1
            counts["aligned"] += prediction is not None
            counts["correct"] += correct
            counts["binary_correct"] += prediction is not None and (
                (expected == "SUPPORTED") == (actual == "SUPPORTED")
            )
            counts["with_documented_alternates"] += actual in acceptable
            counts["false_supported"] += actual == "SUPPORTED" and expected != actual
            confusion[expected][actual] += 1
            for tag in claim["tags"]:
                tags[tag]["claims"] += 1
                tags[tag]["correct"] += correct
                tags[tag]["false_supported"] += actual == "SUPPORTED" and expected != actual
            quote_hit = None
            if original in {"SUPPORTED", "CONTRADICTED", "PARTIAL"} and claim["evidence"]:
                windows = policies[case["doc"]].retrieve(claim["text"], args.top_k)
                quote_hit = all(
                    any(quote in excerpt for window in windows for excerpt in window)
                    for quote in claim["evidence"]
                )
                counts["with_evidence"] += 1
                counts["all_quotes_in_candidates"] += quote_hit
            if correct and expected != "UNSUPPORTED" and prediction and claim["evidence"]:
                counts["correct_with_reference_evidence"] += 1
                counts["returned_a_labelled_quote"] += any(
                    quote in excerpt for quote in claim["evidence"] for excerpt in prediction.evidence
                )
            rows.append({
                "id": identifier, **{key: claim[key] for key in ("text", "tags")},
                "gold": original, "expected": expected, "actual": actual,
                "gold_evidence": claim["evidence"], "all_quotes_in_candidates": quote_hit,
                "result": asdict(prediction) if prediction else None,
            })
        counts["extra_predictions"] += sum(len(leftovers) for leftovers in by_claim.values())
    inference_seconds = perf_counter() - started
    f1_scores = []
    for label in LABELS:
        relevant = sum(confusion[label].values())
        returned = sum(row[label] for row in confusion.values())
        f1_scores.append(2 * confusion[label][label] / (relevant + returned) if relevant + returned else 0.0)
    latencies = sorted(answer_latencies_ms.values())
    report = {
        "model": args.model,
        "top_k": args.top_k,
        "support_threshold": threshold if verifier else None,
        "contradiction_threshold": args.contradiction_threshold if verifier and args.model != "hhem" else None,
        "counts": dict(counts),
        "accuracy": counts["correct"] / counts["claims"],
        "macro_f1": sum(f1_scores) / len(f1_scores),
        "model_startup_seconds": round(startup_seconds, 3),
        "evaluation_seconds": round(inference_seconds, 3),
        "answer_latency_ms": {
            "samples": len(latencies),
            "p50": round(median(latencies), 3),
            "p95": round(latencies[math.ceil(0.95 * len(latencies)) - 1], 3),
        },
        "confusion": {label: dict(confusion[label]) for label in LABELS},
        "by_tag": {tag: dict(totals) for tag, totals in tags.items()},
    }
    print(json.dumps({k: v for k, v in report.items() if k != "by_tag"}, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({**report, "case_latency_ms": answer_latencies_ms, "claims": rows}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
