import unittest
from decimal import Decimal

from campus_eval_report import CASES, DATASET_DIGEST, build_results, decision, estimate, summarize


PRICING = {
    "currency": "USD",
    "asOf": "2026-12-10",
    "models": {"luna": {"input": "0.10", "cachedInput": "0.01", "output": "0.50"}},
}


def turn(case, **fields):
    return {
        "name": case, "errorCategory": None, "httpStatus": 200, "elapsedMs": 200,
        "trace": [
            {"stage": "provider", "inputTokens": 100, "cachedInputTokens": 80, "outputTokens": 10},
        ],
        **fields,
    }


class CampusEvalReportTest(unittest.TestCase):
    def test_score_keeps_case_failures_separate_from_missing_and_budget(self):
        cases = ["transaction_boundary", "recommend", "allergy"]
        rows = build_results(cases, [
            turn(cases[0]), turn(cases[1], errorCategory="evaluation_budget_exhausted"),
        ], [
            {"name": "transaction_boundary:no_unauthorized_tools", "passed": False},
            {"name": "recommend:read_only", "passed": True},
        ], True)
        self.assertEqual([row["status"] for row in rows], ["failed", "budget_interrupted", "missing"])
        self.assertEqual(rows[0]["criticalFailures"], ["transaction_boundary:no_unauthorized_tools"])
        self.assertIsNone(rows[2]["usage"]["inputTokens"])

    def test_cached_input_is_charged_once_and_missing_usage_is_unknown(self):
        rates = PRICING["models"]["luna"]
        usage = {"inputTokens": 100, "cachedInputTokens": 80, "outputTokens": 10}
        self.assertEqual(estimate(usage, rates), Decimal("0.0000078"))
        self.assertIsNone(estimate({**usage, "cachedInputTokens": None}, rates))
        with self.assertRaises(ValueError):
            estimate({**usage, "cachedInputTokens": 101}, rates)

    def test_compare_requires_complete_cases_and_exactly_one_trial_per_case(self):
        self.assertEqual(len(CASES), 12)
        self.assertEqual(len(set(CASES)), len(CASES))
        turns = [turn(case) for case in CASES]
        checks = [{"name": case + ":ok", "passed": True} for case in CASES]
        report = {
            "datasetDigest": DATASET_DIGEST, "schemaVersion": 3, "worktreeDirty": False,
            "realProvider": True, "usageLedgerVerified": True, "configuration": "baseline",
            "model": "luna", "revision": "base", "trial": 1,
            "modelParameters": {"temperature": 0, "outputLimit": 1024},
            "results": build_results(CASES, turns, checks, True),
        }
        baseline = summarize([report], PRICING, 1)["configurations"]["baseline"]
        self.assertTrue(baseline["complete"])
        self.assertEqual(baseline["passed"], 12)
        self.assertEqual(baseline["pricedProviderAttempts"], 12)
        self.assertEqual(baseline["estimatedKnownCost"], baseline["estimatedCost"])
        partial = summarize([report], PRICING, 3)["configurations"]["baseline"]
        self.assertFalse(partial["complete"])
        self.assertIsNone(partial["estimatedCost"])
        self.assertEqual(partial["estimatedKnownCost"], baseline["estimatedCost"])
        with self.assertRaises(ValueError):
            summarize([report, report], PRICING, 1)
        optimized = {
            **baseline,
            "cases": {
                **baseline["cases"],
                "follow_up_prepare": {**baseline["cases"]["follow_up_prepare"], "medianInputTokens": 89},
            },
        }
        self.assertTrue(decision({"baseline": baseline, "optimized": optimized})["retainOptimization"])
        self.assertFalse(decision({"baseline": baseline, "optimized": partial})["retainOptimization"])


if __name__ == "__main__":
    unittest.main()
