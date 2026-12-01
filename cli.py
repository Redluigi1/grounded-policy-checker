"""Check whether an English answer follows from a reference policy."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from checker import check
from examples import CASES, POLICY
from model_backend import MODEL_DEFAULTS, load_verifier


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Reference policy as a UTF-8 text file")
    answer = parser.add_mutually_exclusive_group()
    answer.add_argument("--answer", help="Answer text")
    answer.add_argument("--answer-file", type=Path, help="Answer as a UTF-8 text file")
    parser.add_argument("--model", choices=["exact", *MODEL_DEFAULTS], default="nli")
    args = parser.parse_args()
    if (args.reference is None) != (args.answer is None and args.answer_file is None):
        parser.error("provide the reference and answer together, or omit both to run the examples")
    try:
        reference = args.reference.read_text(encoding="utf-8-sig") if args.reference else POLICY
        if args.answer_file is not None:
            answer_text = args.answer_file.read_text(encoding="utf-8-sig")
        else:
            answer_text = args.answer
        verifier = load_verifier(args.model) if args.model != "exact" else None
    except ImportError:
        parser.exit(2, "Install requirements.txt to use a model, or select --model exact.\n")
    except (OSError, UnicodeError) as exc:
        parser.exit(2, f"{exc}\n")

    if args.reference is None:
        answers = CASES
    else:
        if not reference.strip() or not answer_text.strip():
            parser.error("reference and answer must contain text")
        answers = (("claims", answer_text),)
    results = {
        name: [
            asdict(result)
            for result in check(
                reference, text, verifier=verifier,
                support_threshold=MODEL_DEFAULTS.get(args.model, 0.8),
            )
        ]
        for name, text in answers
    }
    print(json.dumps(results if args.reference is None else results["claims"], indent=2))


if __name__ == "__main__":
    main()
