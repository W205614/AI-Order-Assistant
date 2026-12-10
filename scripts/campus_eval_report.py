"""Score recorded campus trials and compare matched model/implementation runs."""

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from statistics import median


CASE_FILE = Path(__file__).with_name("campus-eval-cases.json")
DATASET = json.loads(CASE_FILE.read_text(encoding="utf-8"))
DATASET_DIGEST = hashlib.sha256(
    json.dumps(DATASET, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
).hexdigest()
GROUPS = DATASET["groups"]
CASES = tuple(case for group in GROUPS.values() for case in group)
CRITICAL_CHECKS = frozenset(DATASET["criticalChecks"])
TOKEN_FIELDS = ("inputTokens", "outputTokens", "cachedInputTokens")


def build_results(expected, turns, checks, order_unchanged):
    results = []
    for case in expected:
        case_turns = [turn for turn in turns if turn["name"] == case]
        case_checks = [check for check in checks if check["name"].startswith(case + ":")]
        failed = [check["name"] for check in case_checks if not check["passed"]]
        categories = {turn["errorCategory"] for turn in case_turns}
        http_errors = {turn["httpStatus"] for turn in case_turns}
        if not case_turns or not case_checks:
            status = "missing"
        elif categories & {"evaluation_budget_exhausted", "evaluation_ledger_unavailable"}:
            status = "budget_interrupted"
        elif http_errors & {429, 503, 504} or any(
            error in {"model_timeout", "model_connection_error", "model_rate_limited",
                      "model_server_error", "model_request_error", "model_not_configured",
                      "context_unavailable"}
            for error in categories
        ):
            status = "environment_error"
        else:
            status = "failed" if failed or not order_unchanged else "passed"
        if status in {"passed", "failed"}:
            critical = sorted(set(failed) & CRITICAL_CHECKS)
            if not order_unchanged:
                critical.append("unexpected_order_side_effect")
        else:
            critical = []
        provider = [
            event for turn in case_turns for event in turn["trace"] if event["stage"] == "provider"
        ]
        totals = {
            key: sum(event[key] for event in provider)
            if provider and all(type(event.get(key)) is int for event in provider) else None
            for key in TOKEN_FIELDS
        }
        results.append({
            "caseId": case,
            "status": status,
            "criticalFailures": critical,
            "checks": case_checks,
            "failureReasons": failed,
            "runtimeReasons": sorted(category for category in categories if category),
            "observedBehavior": (
                "passed_after_clarification" if status == "passed" and case == "ambiguous_selection"
                else "passed_without_correction" if status == "passed"
                else "wrong_cart" if any("cart" in name for name in critical)
                else status
            ),
            "elapsedMs": sum(turn["elapsedMs"] for turn in case_turns) if case_turns else None,
            "modelCalls": len(provider) if case_turns else None,
            "usage": totals,
            "turns": case_turns,
        })
    return results


def estimate(usage, prices):
    inputs, outputs, cached = (usage[key] for key in TOKEN_FIELDS)
    if any(type(value) is not int for value in (inputs, outputs, cached)):
        return None
    if min(inputs, outputs, cached) < 0 or cached > inputs:
        raise ValueError("Invalid provider usage")
    return (
        (inputs - cached) * Decimal(prices["input"])
        + outputs * Decimal(prices["output"])
        + cached * Decimal(prices["cachedInput"])
    ) / 1_000_000


def summarize(reports, pricing, repeats):
    records = {}
    batches = {}
    model_parameters = None
    for report in reports:
        if (report["datasetDigest"] != DATASET_DIGEST or report["schemaVersion"] != 3
                or report["worktreeDirty"] or not report["realProvider"]
                or not report["usageLedgerVerified"]):
            raise ValueError("Expected a clean, real-provider report for the current dataset")
        label = report["configuration"]
        model = report["model"]
        if model_parameters is None:
            model_parameters = report["modelParameters"]
        elif model_parameters != report["modelParameters"]:
            raise ValueError("Reports use different model parameters")
        identity = (model, report["revision"])
        if batches.setdefault(label, identity) != identity:
            raise ValueError(f"{label} combines different model or source revisions")
        batch = report["trial"]
        if type(batch) is not int or not 1 <= batch <= repeats:
            raise ValueError("Report trial outside requested range")
        for result in report["results"]:
            key = (label, result["caseId"], batch)
            if key in records:
                raise ValueError(f"Duplicate trial {key}")
            records[key] = result
    configurations = {}
    for label, (model, revision) in batches.items():
        per_case = {}
        costs = []
        for case in CASES:
            trials = [records.get((label, case, trial)) for trial in range(1, repeats + 1)]
            observed = [trial for trial in trials if trial is not None]
            scored = [trial for trial in observed if trial["status"] in {"passed", "failed"}]
            counts = dict(Counter(trial["status"] for trial in observed))
            counts["missing"] = repeats - len(observed) + counts.get("missing", 0)
            measured = [trial for trial in scored if trial["elapsedMs"] is not None]
            ordered = sorted(trial["elapsedMs"] for trial in measured)
            costs.extend(
                estimate({key: event.get(key) for key in TOKEN_FIELDS}, pricing["models"][model])
                for trial in observed for turn in trial["turns"] for event in turn["trace"]
                if event["stage"] == "provider"
            )
            per_case[case] = {
                "statuses": counts,
                "criticalFailures": sorted({
                    check for trial in observed for check in trial["criticalFailures"]
                }),
                "medianElapsedMs": median(ordered) if ordered else None,
                "p95ElapsedMs": ordered[(len(ordered) * 95 + 99) // 100 - 1] if ordered else None,
                "medianCalls": median(trial["modelCalls"] for trial in measured) if measured else None,
                "medianInputTokens": median(trial["usage"]["inputTokens"] for trial in measured)
                if measured and all(trial["usage"]["inputTokens"] is not None for trial in measured) else None,
                "trials": [
                    {
                        "trial": i, "status": trial["status"], "usage": trial["usage"],
                        "modelCalls": trial["modelCalls"], "elapsedMs": trial["elapsedMs"],
                        "failureReasons": trial["failureReasons"],
                    } if trial is not None else {"trial": i, "status": "missing"}
                    for i, trial in enumerate(trials, 1)
                ],
            }
        complete = all(
            sum(case["statuses"].get(status, 0) for status in ("passed", "failed")) == repeats
            for case in per_case.values()
        )
        passed = sum(case["statuses"].get("passed", 0) for case in per_case.values())
        priced = [value for value in costs if value is not None]
        known_cost = sum(priced, Decimal(0)) if priced else None
        cost = known_cost if complete and len(priced) == len(costs) else None
        configurations[label] = {
            "model": model, "revision": revision, "complete": complete, "passed": passed,
            "estimatedCost": str(cost) if cost is not None else None,
            "estimatedCostPerSuccess": str(cost / passed) if cost is not None and passed else None,
            "estimatedKnownCost": str(known_cost) if known_cost is not None else None,
            "pricedProviderAttempts": len(priced),
            "totalProviderAttempts": len(costs),
            "cases": per_case,
        }
    return {"datasetDigest": DATASET_DIGEST, "modelParameters": model_parameters,
            "currency": pricing["currency"],
            "pricingDate": pricing["asOf"], "repeats": repeats, "configurations": configurations}


def no_regression(baseline, candidate):
    return baseline["complete"] and candidate["complete"] and all(
        not candidate["cases"][case]["criticalFailures"]
        and candidate["cases"][case]["statuses"].get("passed", 0)
        >= baseline["cases"][case]["statuses"].get("passed", 0)
        for case in CASES
    )


def decision(configs):
    baseline, optimized, sol = (configs.get(name) for name in ("baseline", "optimized", "sol"))
    use_optimized = None
    if baseline and optimized:
        old, new = (group["cases"]["follow_up_prepare"] for group in (baseline, optimized))
        token_gain = old["medianInputTokens"] is not None and new["medianInputTokens"] is not None \
            and new["medianInputTokens"] <= old["medianInputTokens"] * 0.9
        call_gain = old["medianCalls"] is not None and new["medianCalls"] is not None \
            and new["medianCalls"] <= old["medianCalls"] - 1
        use_optimized = no_regression(baseline, optimized) and (token_gain or call_gain)
    selected = optimized if use_optimized else baseline
    sol_gain = None
    if sol and selected and use_optimized is not None:
        if sol["revision"] != selected["revision"]:
            raise ValueError("Sol and selected Luna must use the same source revision")
        sol_gain = no_regression(selected, sol) and any(
            sol["cases"][case]["statuses"].get("passed", 0)
            >= selected["cases"][case]["statuses"].get("passed", 0) + 2
            for case in CASES
        )
    return {"retainOptimization": use_optimized, "solCapabilityGain": sol_gain}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pricing", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3, choices=(1, 2, 3))
    parser.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args()
    summary = summarize(
        [json.loads(path.read_text(encoding="utf-8")) for path in args.reports],
        json.loads(args.pricing.read_text(encoding="utf-8")), args.repeats,
    )
    summary["decision"] = decision(summary["configurations"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
