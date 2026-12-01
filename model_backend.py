"""Load pinned ONNX verifiers and run them on CPU."""
import platform
from pathlib import Path

from checker import Scores

MODEL_DEFAULTS = {"nli": 0.8, "hhem": 0.5, "ettin": 0.8}
CACHE = Path(__file__).resolve().parent / ".cache" / "models"
# HHEM input format from Vectara's HHEMv2Config, Apache-2.0.
HHEM_PROMPT = "<pad> Determine if the hypothesis is true given the premise?\n\nPremise: {}\n\nHypothesis: {}"
ARTIFACTS = {
    "nli": (
        "cross-encoder/nli-deberta-v3-small",
        "fa2804872c3b4bd748f38c0185cc85775361e735",
        "onnx/model_quint8_avx2.onnx",
    ),
    "ettin": (
        "onnx-community/EttinX-nli-xxs-ONNX",
        "73b90d860eddcece951b2f6776145fbc4df5be77",
        "onnx/model_int8.onnx",
    ),
    "hhem": (
        "FamiliarTools/HHEM-2.1-Open-onnx",
        "837e48491cbfe5a7334b26b6e2e9d7b2ff074b12",
        "model.onnx",
    ),
}


class OnnxVerifier:
    def __init__(self, model: str) -> None:
        import numpy as np
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        repo, revision, graph = ARTIFACTS[model]
        if model == "nli" and platform.machine().lower() in {"aarch64", "arm64"}:
            graph = "onnx/model_qint8_arm64.onnx"
        kwargs = {"revision": revision, "cache_dir": CACHE, "token": False}
        self.model = model
        self.np = np
        self.tokenizer = Tokenizer.from_file(hf_hub_download(repo, "tokenizer.json", **kwargs))
        pad_id = self.tokenizer.token_to_id("<pad>" if model == "hhem" else "[PAD]")
        self.tokenizer.enable_padding(pad_id=pad_id)
        self.tokenizer.enable_truncation(max_length=512)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            hf_hub_download(repo, graph, **kwargs),
            sess_options=options, providers=["CPUExecutionProvider"],
        )
        self.input_names = [tensor.name for tensor in self.session.get_inputs()]

    def score(self, premises: list[str], claim: str) -> list[Scores]:
        np = self.np
        if self.model != "hhem":
            encodings = self.tokenizer.encode_batch([(premise, claim) for premise in premises])
        else:
            encodings = self.tokenizer.encode_batch([
                HHEM_PROMPT.format(premise, claim) for premise in premises
            ])
        fields = {
            "input_ids": "ids", "attention_mask": "attention_mask", "token_type_ids": "type_ids",
        }
        inputs = {
            name: np.array([getattr(encoding, fields[name]) for encoding in encodings], dtype=np.int64)
            for name in self.input_names
        }
        logits, = self.session.run(None, inputs)
        if self.model == "hhem":
            logits = logits[:, 0, :]
        weights = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs = weights / weights.sum(axis=1, keepdims=True)
        if self.model != "hhem":
            # Both NLI models use contradiction, entailment, neutral order.
            return [Scores(float(row[1]), float(row[0])) for row in probs]
        return [Scores(float(row[1])) for row in probs]


def load_verifier(model: str) -> OnnxVerifier:
    return OnnxVerifier(model)
