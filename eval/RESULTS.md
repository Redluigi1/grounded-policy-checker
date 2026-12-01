# Grounding benchmark

The hand-labelled set has 20 full answers against three public policy excerpts. The benchmark runs the normal answer-splitting and checking path. The splitter aligned all 61 factual claims. Scoring excludes one apology and maps the two `PARTIAL` annotations to `UNSUPPORTED`, since those claims are insufficiently grounded as written. The original annotations and reference excerpts are preserved.

| Verifier | Passages scored per claim | Correct, 3 labels | Correct, supported vs. flagged | Macro F1, 3 labels | False approvals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normalized exact match | 0 model calls | 14/61 | 27/61 | 0.137 | 0/26 |
| DeBERTa-small NLI | Up to 8 | 42/61 | 49/61 | 0.635 | 2/26 |
| HHEM-2.1-Open | Up to 8 | 44/61 | 54/61 | 0.511 | 4/26 |
| HHEM-2.1-Open | Up to 2 | 42/61 | 52/61 | 0.490 | 4/26 |
| EttinX NLI XXS INT8 | Up to 2 | 43/61 | 48/61 | 0.658 | 4/26 |
| **DeBERTa-small NLI** | **Up to 2** | **48/61** | **55/61** | **0.724** | **2/26** |

HHEM has a binary support score, so the supported-vs.-flagged column gives both models the same task. A false approval is a claim labelled contradicted, unsupported, or partial that the checker called supported. The table uses strict annotations. The selected configuration would score 49/61 if it also received credit for the alternate label explicitly allowed on the two-quart-bag claim.

DeBERTa with two passages made fewer spurious contradiction calls than it did with eight and correctly identified 31 of 35 supported claims. Its shortlist contained every labelled excerpt for 43 of the 50 claims with gold support or contradiction evidence, including the two partial claims. Of the 40 correctly classified supported or contradicted claims, 37 returned at least one labelled quote. EttinX uses a 17 MB graph and is the fastest neural option measured. DeBERTa remains the default because it made two fewer false approvals and got five more verdicts right.

## Latency

Measured on Windows with Python 3.11 and the Intel Core i7-12650H. ONNX Runtime used four CPU threads. Cached startup measures verifier initialization with weights already on disk. Each warm run timed 20 full answers after one untimed answer. The per-answer metrics include claim splitting, retrieval, and inference. They exclude downloads, model initialization, and benchmark scoring.

| Verifier | Passages per claim | Cached startup | Median per answer | P95 per answer |
| --- | ---: | ---: | ---: | ---: |
| Normalized exact match | 0 model calls | — | 0.72 ms | 1.04 ms |
| **DeBERTa-small NLI** | **Up to 2** | **1.34 s** | **125 ms** | **160 ms** |
| DeBERTa-small NLI | Up to 8 | 1.12 s | 569 ms | 699 ms |
| HHEM-2.1-Open | Up to 2 | 1.19 s | 255 ms | 317 ms |
| HHEM-2.1-Open | Up to 8 | 1.13 s | 1,191 ms | 1,612 ms |
| EttinX NLI XXS INT8 | Up to 2 | 0.57 s | 15.6 ms | 20.0 ms |

P95 uses the nearest-rank estimate on 20 samples. These are measurements on one CPU and this set of short policies.

## Failure examples

- **Actor changes.** `dot-06:3` was falsely approved. The cited seven-business-day rule applies to airlines issuing refunds. The answer assigned the duty to passengers requesting refunds.
- **Missing prerequisites.** `tsa-03:1` was falsely approved. The retrieved paragraph and list item cover the sealed bag condition. Other list items require a receipt and set a time limit.
- **Question context.** In `ftc-04:2` the customer’s question says the sale was on a Friday. The answer sentence does not repeat that detail, so a standalone policy-and-answer checker cannot use it. The label stays as annotated.

The set informed the choice of model and shortlist size. The results characterize these three documents and authored cases. A new set of policies would be needed to measure generalization. [ContractNLI](https://aclanthology.org/2021.findings-emnlp.164/) is a reference for evaluating evidence across several spans and testing exceptions in policy-like documents.

## Reproduce

Run these commands from the repository root. Supply `--output report.json` for the confusion matrix, per-tag breakdown, evidence coverage, per-answer latency, and per-claim output in one file.

```sh
python -m eval.benchmark --model exact
python -m eval.benchmark --model nli --top-k 8
python -m eval.benchmark --model hhem --top-k 8
python -m eval.benchmark --model hhem
python -m eval.benchmark --model ettin
python -m eval.benchmark --model nli
```
