"""Check English support-answer claims against a supplied reference."""
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

DEFAULT_TOP_K = 2

BREAK = re.compile(r"(?<=[.!?;])\s+")
ABBREVIATION = re.compile(r"(?:\b(?:Mr|Mrs|Ms|Dr|vs|etc)\.|\b(?:[A-Za-z]\.){2,})$", re.I)
BULLET = re.compile(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)")
WORD = re.compile(r"\d+(?:\.\d+)?|[a-z]+(?:'[a-z]+)?")
COMMON_WORDS = frozenset(
    "a an and are as at be been by can do for from had has have if in is it its may of "
    "on or our so than that the their them then there these they this to was we were will "
    "with would you your yes".split()
)
PLEASANTRY = re.compile(
    r"(?:i(?: am|'m) sorry(?: (?:about|for) (?:that|your experience|the inconvenience))?"
    r"|sorry(?: about that| for the inconvenience)?|thank you(?: for (?:your patience|reaching out))?"
    r"|thanks(?: for reaching out)?|hello|hi)[.!?]*"
)


@dataclass(frozen=True)
class Result:
    claim: str
    verdict: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Scores:
    support: float
    contradiction: float = 0.0


class Verifier(Protocol):
    def score(self, premises: list[str], claim: str) -> list[Scores]: ...


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("’", "'").replace("‘", "'")
    text = text.replace("“", '"').replace("”", '"')
    return " ".join(text.casefold().split())


def split_sentences(line: str) -> list[str]:
    parts = []
    start = 0
    for boundary in BREAK.finditer(line):
        candidate = line[start:boundary.start()].strip()
        if not ABBREVIATION.search(candidate):
            parts.append(candidate)
            start = boundary.end()
    parts.append(line[start:].strip())
    return [part for part in parts if part]


def split_claims(answer: str) -> list[str]:
    return [
        sentence
        for line in answer.splitlines()
        for sentence in split_sentences(BULLET.sub("", line))
        if not PLEASANTRY.fullmatch(normalize(sentence))
    ]


def evidence_windows(reference: str) -> list[tuple[str, ...]]:
    """Keep policy excerpts verbatim, including lead-ins that govern list items."""
    windows = []
    previous_tail = ""
    for block in re.split(r"\r?\n[ \t]*\r?\n", reference):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        lead = previous_tail if previous_tail and (
            previous_tail.endswith(":")
            or (len(lines) > 1 and previous_tail[-1] not in ".!?;")
        ) else ""
        for line in lines:
            parts = split_sentences(line)
            if lead:
                windows.append((lead, line))
            else:
                windows.extend((part,) for part in parts)
                windows.extend(zip(parts, parts[1:]))
            if parts[-1].endswith(":"):
                lead = parts[-1]
            elif not previous_tail or lead != previous_tail:
                if line.endswith((".", "!", "?")):
                    lead = ""
            previous_line_tail = parts[-1]
        previous_tail = previous_line_tail
    return list(dict.fromkeys(windows))


def terms(text: str) -> set[str]:
    return set(WORD.findall(normalize(text))) - COMMON_WORDS


@dataclass
class Policy:
    windows: list[tuple[str, ...]]
    keywords: list[set[str]]
    frequency: Counter[str]

    @classmethod
    def from_text(cls, text: str) -> "Policy":
        windows = evidence_windows(text)
        keywords = [terms(" ".join(window)) for window in windows]
        frequency = Counter(word for words in keywords for word in words)
        return cls(windows, keywords, frequency)

    def retrieve(self, claim: str, limit: int) -> list[tuple[str, ...]]:
        """Use rarer shared terms to rank evidence candidates."""
        claim_terms = terms(claim)
        weights = {
            word: math.log1p(len(self.windows) / count)
            for word in claim_terms
            if (count := self.frequency[word])
        }
        ranked = sorted(
            zip(self.windows, self.keywords),
            key=lambda row: (
                -sum(weights[word] for word in sorted(weights.keys() & row[1])),
                len(row[1]),
            ),
        )
        return [window for window, _ in ranked[:limit]]


def classify(
    claim: str,
    windows: list[tuple[str, ...]],
    scores: list[Scores],
    support_threshold: float,
    contradiction_threshold: float,
) -> Result:
    best_support = max(range(len(scores)), key=lambda i: scores[i].support)
    best_conflict = max(range(len(scores)), key=lambda i: scores[i].contradiction)
    support = scores[best_support].support
    conflict = scores[best_conflict].contradiction
    if conflict >= contradiction_threshold and (support < support_threshold or conflict >= support):
        return Result(claim, "CONTRADICTED", windows[best_conflict])
    if support >= support_threshold:
        return Result(claim, "SUPPORTED", windows[best_support])
    return Result(claim, "UNSUPPORTED")


def check(
    reference: str,
    answer: str,
    *,
    verifier: Verifier | None = None,
    top_k: int = DEFAULT_TOP_K,
    support_threshold: float = 0.8,
    contradiction_threshold: float = 0.8,
) -> list[Result]:
    """Return one verdict per detected claim. A verifier adds semantic checking."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    if not (0 < support_threshold <= 1 and 0 < contradiction_threshold <= 1):
        raise ValueError("thresholds must be greater than zero and at most one")
    policy = Policy.from_text(reference)
    results = []
    for claim in split_claims(answer):
        if not policy.windows:
            results.append(Result(claim, "UNSUPPORTED"))
            continue
        if verifier is None:
            exact = next(
                (window for window in policy.windows if len(window) == 1
                 and normalize(window[0]) == normalize(claim)), ()
            )
            results.append(Result(claim, "SUPPORTED" if exact else "UNSUPPORTED", exact))
            continue
        windows = policy.retrieve(claim, top_k)
        scores = verifier.score(["\n".join(window) for window in windows], claim)
        results.append(classify(claim, windows, scores, support_threshold, contradiction_threshold))
    return results
