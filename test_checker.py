import unittest

from checker import Scores, check, evidence_windows, split_claims
from examples import CASES, POLICY


class CheckerTests(unittest.TestCase):
    def test_demo_verdicts_and_evidence(self):
        expected = [
            ["SUPPORTED"],
            ["UNSUPPORTED"],
            ["SUPPORTED", "UNSUPPORTED"],
        ]
        for (name, answer), labels in zip(CASES, expected):
            with self.subTest(name=name):
                result = check(POLICY, answer)
                self.assertEqual([claim.verdict for claim in result], labels)
                for claim in result:
                    if claim.verdict == "SUPPORTED":
                        self.assertTrue(claim.evidence)
                        self.assertTrue(all(quote in POLICY for quote in claim.evidence))
                    else:
                        self.assertEqual(claim.evidence, ())

    def test_model_evidence_preserves_scope_and_splits_answer(self):
        reference = "These items are excluded:\n\n- Glass bottles.\n- Porcelain plates."
        # Include the lead-in for each item so an exclusion cannot look like permission.
        clause = ("These items are excluded:", "- Glass bottles.")
        self.assertIn(clause, evidence_windows(reference))
        self.assertIn(clause, evidence_windows(reference.replace("\n", "\r\n")))
        self.assertNotIn(("- Glass bottles.",), evidence_windows(reference))
        self.assertEqual(
            split_claims("1. The U.S. office opens at 9.5 hours.\n2. It closes at 5."),
            ["The U.S. office opens at 9.5 hours.", "It closes at 5."],
        )

        class ConflictingModel:
            def score(self, premises, claim):
                return [
                    Scores(0.01, 0.98) if "\n".join(clause) == premise else Scores(0.02, 0.1)
                    for premise in premises
                ]

        result, = check(reference, "Glass bottles are allowed.", verifier=ConflictingModel())
        self.assertEqual(result.verdict, "CONTRADICTED")
        self.assertEqual(result.evidence, clause)


if __name__ == "__main__":
    unittest.main()
