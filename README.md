# Grounded Policy Checker

Give the checker an English policy and a support answer. It returns a verdict for each detected claim and quotes the policy for supported or contradicted claims.

## Run the semantic demo in one command

From the repository root, with Docker and the Compose plugin installed:

```sh
docker compose run --rm --build -T checker
```

The first build downloads Python dependencies and the pinned DeBERTa model. The container then prints verdicts for the three fictional examples. Subsequent builds reuse those layers. The Docker demo is smoke-tested in [GitHub Actions](https://github.com/Redluigi1/grounded-policy-checker/actions/workflows/docker-demo.yml) on Linux x86-64 and ARM64.

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, this command also runs the semantic demo:

```sh
uv run --python 3.11 --with-requirements requirements.txt python cli.py
```

## Run with Python

Try all three fictional examples with Python and the built-in exact-match checker.

```sh
python cli.py --model exact
```

For the default semantic checker, install the dependencies and rerun the examples. The first run downloads a pinned, architecture-specific DeBERTa ONNX graph and tokenizer. The x86-64 graph uses AVX2 and is about 173 MB. ARM64 uses its own graph. The latency benchmark uses Python 3.11 on Windows.

```sh
python -m pip install -r requirements.txt
python cli.py
```

Check your own policy and answer with these arguments. Use `--answer-file` for an answer stored in a UTF-8 file.

```sh
python cli.py --reference eval/references/dot_refunds.txt --answer "Refunds for credit card purchases are issued within 14 business days."
```

The JSON verdicts are `SUPPORTED` when the evidence supports the whole claim, `CONTRADICTED` when the evidence conflicts with it, and `UNSUPPORTED` when neither scored strongly enough. The evidence excerpts come verbatim from the supplied policy.

## Web demo

Run the same semantic checker in a browser with Streamlit.

```sh
python -m pip install -r requirements.txt streamlit
python -m streamlit run streamlit_app.py
```

For Streamlit Community Cloud, use this repository, branch `main`, and entry point `streamlit_app.py`. The web app uses the same DeBERTa model and evidence as the CLI.

## How it works

1. Split the answer on sentence and bullet boundaries and skip common standalone greetings or apologies.
2. Extract policy sentences and adjacent pairs. Attach list lead-ins to their items so a bullet keeps cues such as “these items are excluded.”
3. Rank evidence by shared terms, giving rarer terms more weight. Score the top two passages with a natural language inference model. An entailment or contradiction score needs to reach 0.80 to produce the corresponding verdict.

Python callers can use `checker.check(reference, answer)` for exact matching or pass `verifier=load_verifier("nli")` from `model_backend` for semantic checking. `--model hhem` runs the binary HHEM model from the comparison. It returns support scores and therefore uses the `SUPPORTED` and `UNSUPPORTED` labels. `--model ettin` runs the smaller three-label alternative.

## Verify

```sh
python -m unittest -v
python eval/validate_golden.py
python -m eval.benchmark --model nli
```

DeBERTa with two passages got 48 of 61 scored claims right and falsely approved 2 of the 26 claims that should have been flagged. With the model loaded, the median was 125 ms per answer and P95 was 160 ms on the test CPU. The golden set spans three policies and informed model selection. See the full comparison, commands, and errors in [eval/RESULTS.md](eval/RESULTS.md).

## Limitations

A sentence can contain multiple facts, and two relevant passages can still miss a required condition. The selected model treated an airline’s refund deadline as a deadline for the passenger to request a refund in one eval case. It can also confuse separate deadlines or omit one of several policy conditions. I’d expand the evaluation with held-out policies and paired examples that change a single actor or eligibility condition.

Models tested include [DeBERTa-small NLI](https://huggingface.co/cross-encoder/nli-deberta-v3-small), [EttinX NLI XXS](https://huggingface.co/onnx-community/EttinX-nli-xxs-ONNX), and [Vectara HHEM-2.1-Open](https://huggingface.co/vectara/hallucination_evaluation_model), using the [FamiliarTools ONNX export](https://huggingface.co/FamiliarTools/HHEM-2.1-Open-onnx).
