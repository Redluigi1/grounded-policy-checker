# Grounded Policy Checker

Give the checker an English policy and a support answer. It returns a verdict for each detected claim and quotes the policy for supported or contradicted claims.

## Run

Try all three fictional examples with Python and the built-in exact-match checker.

```sh
python cli.py --model exact
```

For the default semantic checker, install the dependencies and rerun the examples. The first run downloads about 173 MB of pinned DeBERTa ONNX weights plus a tokenizer. Inference runs locally on an x86-64 CPU with AVX2. The examples and benchmark were verified with Python 3.11 on Windows.

```sh
python -m pip install -r requirements.txt
python cli.py
```

Check your own policy and answer with these arguments. Use `--answer-file` for an answer stored in a UTF-8 file.

```sh
python cli.py --reference eval/references/dot_refunds.txt --answer "Refunds for credit card purchases are issued within 14 business days."
```

The JSON verdicts are `SUPPORTED` when the evidence supports the whole claim, `CONTRADICTED` when the evidence conflicts with it, and `UNSUPPORTED` when neither scored strongly enough. The evidence excerpts come verbatim from the supplied policy.

## How it works

1. Split the answer on sentence and bullet boundaries and skip common standalone greetings or apologies.
2. Extract policy sentences and adjacent pairs. Attach list lead-ins to their items so a bullet keeps cues such as “these items are excluded.”
3. Rank evidence by shared terms, giving rarer terms more weight. Score the top two passages with a natural language inference model. An entailment or contradiction score needs to reach 0.80 to produce the corresponding verdict.

Python callers can use `checker.check(reference, answer)` for exact matching or pass `verifier=load_verifier("nli")` from `model_backend` for semantic checking. `--model hhem` runs the second model from the comparison. It returns support scores and therefore uses the `SUPPORTED` and `UNSUPPORTED` labels.

## Verify

```sh
python -m unittest -v
python eval/validate_golden.py
python -m eval.benchmark --model nli
```

DeBERTa with two passages got 48 of 61 scored claims right and falsely approved 2 of the 26 claims that should have been flagged. The golden set spans three policies and informed model selection. See the full comparison, commands, and errors in [eval/RESULTS.md](eval/RESULTS.md).

## Limitations

A sentence can contain multiple facts, and two relevant passages can still miss a required condition. The selected model treated an airline’s refund deadline as a deadline for the passenger to request a refund in one eval case. It can also confuse separate deadlines or omit one of several policy conditions. I’d expand the evaluation with held-out policies and paired examples that change a single actor or eligibility condition.

The two models are [DeBERTa-small NLI](https://huggingface.co/cross-encoder/nli-deberta-v3-small) and [Vectara HHEM-2.1-Open](https://huggingface.co/vectara/hallucination_evaluation_model), using the [FamiliarTools ONNX export](https://huggingface.co/FamiliarTools/HHEM-2.1-Open-onnx).
