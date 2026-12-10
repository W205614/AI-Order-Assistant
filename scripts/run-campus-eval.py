"""Run independently budgeted batches against an isolated Compose deployment."""

import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

from campus_eval_report import GROUPS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", required=True)
    parser.add_argument("--project", default="ai-order-eval")
    parser.add_argument("--base-url", default="http://127.0.0.1:19090")
    parser.add_argument("--override", action="append", default=[])
    parser.add_argument("--model", required=True)
    parser.add_argument("--configuration", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--runs", type=int, default=3, choices=(1, 2, 3))
    parser.add_argument("--group", action="append", choices=tuple(GROUPS))
    parser.add_argument("--fixture-provider", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not (re.fullmatch(r"ai-order-eval(?:-[a-z0-9-]+)?", args.project)
            or args.fixture_provider and args.project == "ai-order-clean"):
        parser.error("Use an isolated ai-order-eval project")
    if not all(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", value)
               for value in (args.run_id, args.configuration)):
        parser.error("Invalid run ID or configuration label")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    # Include the explicit paid override last so other deployment overrides cannot
    # silently redirect the run to a fixture model or disable its ledger.
    compose = ["docker", "compose", "--env-file", args.env_file, "-p", args.project]
    for path in ["docker-compose.yml", "deploy/compose/isolated.yml", *args.override,
                 "deploy/compose/model-eval.yml"]:
        compose.extend(["-f", path])
    if args.fixture_provider:
        compose.extend(["-f", "deploy/compose/eval-fixture.yml"])
    run_case = runpy.run_path(str(Path(__file__).with_name("test-campus-live-model.py")))["main"]
    platform = []
    try:
        return execute_batches(args, parser, revision, compose, run_case, platform)
    finally:
        for session in platform:
            session.close()


def execute_batches(args, parser, revision, compose, run_case, platform):
    reports = []
    fixture_started = False
    for trial in range(1, args.runs + 1):
        for group in args.group or GROUPS:
            name = f"{args.configuration}-{trial}-{group}"
            output = args.output / (name + ".json")
            fixture = args.output / "fixtures" / (name + ".json")
            if output.exists():
                parser.error(f"{output} already exists; preserve it when investigating the run")
            run_id = f"{args.run_id}-{trial}-{group}"
            env = {**os.environ, "CAMPUS_EVAL_LLM_MODEL": args.model,
                   "CAMPUS_EVAL_RUN_ID": run_id, "APP_REVISION": revision}
            services = ["agent"]
            if args.fixture_provider:
                env.update(CAMPUS_EVAL_LLM_API_KEY="fixture-only",
                           CAMPUS_EVAL_LLM_BASE_URL="http://model-fixture:8801/v1")
                if not fixture_started:
                    subprocess.run([
                        *compose, "up", "--force-recreate", "--no-deps", "--no-build", "-d",
                        "--wait", "--wait-timeout", "45", "model-fixture",
                    ], env=env, check=True)
                    fixture_started = True
                services.append("model-fixture")
            subprocess.run(
                [*compose, "up", "--no-deps", "--no-build", "-d", "--wait",
                 "--wait-timeout", "45", *services], env=env, check=True,
            )
            result = run_case([
                "--base-url", args.base_url, "--project", args.project, "--env-file", args.env_file,
                "--configuration", args.configuration, "--group", group, "--trial", str(trial),
                "--expected-model", args.model, "--expected-run-id", run_id,
                "--revision", revision, "--fixture", str(fixture), "--report", str(output),
                *(["--fixture-provider"] if args.fixture_provider else []),
            ], shared_platform=platform)
            if not output.exists():
                raise SystemExit(f"Missing report for {name}")
            report = json.loads(output.read_text(encoding="utf-8"))
            if not report["usageLedgerVerified"]:
                raise SystemExit(f"Incomplete case or provider accounting in {name}")
            reports.append(result == 0)
    return 0 if all(reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
