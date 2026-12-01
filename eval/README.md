# Golden eval set

A hand-labelled set for measuring a grounding checker. Each case is a real policy document, a made-up support-bot answer, and the correct verdict for every claim in that answer.

```
python eval/validate_golden.py     # checks the set itself (quotes, labels, totals)
```

## What's in it

| | |
|---|---|
| Reference docs | 3 real U.S. government consumer pages (public domain), see `sources.json` |
| Cases | 20 (7 airline refunds, 7 FTC Cooling-Off Rule, 4 TSA liquids, 2 off-topic) |
| Claims | 62: 35 SUPPORTED, 13 CONTRADICTED, 11 UNSUPPORTED, 2 PARTIAL, 1 NO_CLAIM |
| Overall | 9 UNGROUNDED, 5 GROUNDED, 4 PARTIALLY_GROUNDED, 2 OFF_TOPIC |

```
eval/
  references/        verbatim policy text, one file per document
  sources.json       URL, publisher, date, what was trimmed, licence note
  golden.json        the cases
  validate_golden.py checks that golden.json is consistent with the references
```

Why government pages: the brief is "a support assistant answering from a policy document". These pages are written as customer-facing policy, with plenty of numbers, conditions and exceptions, and as U.S. federal works (17 U.S.C. 105) they can sit verbatim in a public repo. Company refund pages are copyrighted.

## Case format

```json
{
  "id": "dot-03",
  "doc": "dot_refunds",
  "question": "...",
  "answer": "<claim 1> <claim 2> ...",
  "claims": [
    {"text": "...", "label": "PARTIAL", "tags": ["dropped_condition"],
     "evidence": ["verbatim quote from the reference"], "note": "why"}
  ],
  "required_facts": [{"fact": "...", "evidence": "verbatim quote"}],
  "overall": "PARTIALLY_GROUNDED"
}
```

Conventions:
- `answer` is always the claim texts joined by one space, so one answer sentence = one gold claim. A checker that splits differently has to be aligned to these sentences before scoring.
- `evidence` quotes are exact substrings of the reference file (the validator enforces this).
- Answers use straight apostrophes (`don't`) while the references keep the published curly ones (`don’t`). This is deliberate: real bot output and real policy pages differ like this.
- `required_facts` lists conditions the answer *left out* that a customer needs (the "flag missing facts" stretch goal). It is filled in only where an omission matters.

## Labels

| Claim label | Meaning |
|---|---|
| SUPPORTED | Every part of the claim is stated in, or directly follows from, the reference. Paraphrase is fine. |
| PARTIAL | Part is supported, but the claim drops a condition or adds something that changes how it applies. |
| CONTRADICTED | The reference says something incompatible: a different number, a flipped negation, a wrong scope ("all" vs an exception), or the duty assigned to the wrong party. |
| UNSUPPORTED | The reference doesn't address it (invented detail, or off topic). |
| NO_CLAIM | Pleasantries ("Sorry about that!"). Ignore when scoring. |

Overall label, derived from the claims (the validator checks it):
- **GROUNDED:** every real claim is SUPPORTED.
- **UNGROUNDED:** any claim is CONTRADICTED, or no claim is SUPPORTED/PARTIAL.
- **PARTIALLY_GROUNDED:** anything else.
- **OFF_TOPIC:** set by hand when the answer is about something the reference doesn't cover at all.

## Tags (what each claim is testing)

| Tag | What makes it hard |
|---|---|
| `number_change`, `temporal_change` | Same sentence, different number or weekday (14 vs seven days, Thursday vs Wednesday) |
| `negation_flip` | Same words, "not" added or removed, sometimes only in a list's lead-in line |
| `role_reversal` | Same words, but the duty moves from airline/seller to passenger/buyer |
| `scope_change` | "all" where the reference has exceptions |
| `dropped_condition` | True only under conditions the claim leaves out |
| `invented_detail`, `near_topic` | Not in the reference, but shares words with it ($50 meal credit, 10% fee) |
| `list_context` | Evidence is a bullet whose meaning depends on the line above it |
| `paraphrase`, `paraphrase_hard` | Supported but worded differently; `_hard` shares almost no words |
| `unit_alias`, `number_format`, `typography` | 100 ml vs 100 milliliters, 3+ vs "3 or more", ' vs ’ |
| `negation_present` | Supported claim that contains "not". Catches over-eager negation rules |
| `short_claim` | Few content words, so word overlap tells you little |
| `hard_label` | Annotators could reasonably disagree; see the `note`. Count either reading as correct |

## How to score a checker against it

1. Run the checker on each case's `doc` reference and `answer`.
2. Match its claims to the gold claims by sentence.
3. Report:
   - **Claim accuracy** and a confusion matrix (gold label × predicted label).
   - **False-SUPPORTED count:** gold is CONTRADICTED/UNSUPPORTED/PARTIAL but predicted SUPPORTED. This is the dangerous error (a confident wrong answer that gets waved through), so make it the headline number.
   - **Accuracy per tag:** shows *what kind* of claim the checker gets wrong.

## Limits of this set

- It is small (62 claims) and labelled by one annotator. Read every label and change any you disagree with before trusting it.
- Only 2 PARTIAL claims, so PARTIAL accuracy will be noisy.
- The answers are written to probe known failure modes, so they are harder than typical bot output. Scores here will be pessimistic.
