"""Unit test scorer: extract code and run tests via Docker sandbox."""

import re
from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.scoring.extractors import extract_code_block
from capability.agent import RunTrace
from capability.tasks_loader import Task


class UnitTestsScorer(Scorer):
    """Score by extracting code and running unit tests in a sandbox."""

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        text = trace.final_text or ""

        # Extract code
        language = data.get("language", "python")
        extract_mode = data.get("extract", "code_block")

        if extract_mode == "code_block":
            code = extract_code_block(text, language)
        else:
            code = text.strip()

        if not code:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "No code found in output"},
            )

        entrypoint = data.get("entrypoint", "solution")
        test_timeout = data.get("timeout_s", 10)

        # Build test code
        if "test_code" in data:
            # Custom test code provided in YAML
            tests_code = f"from solution import {entrypoint}\n\n{data['test_code']}"
        elif "tests" in data:
            # Generate test assertions from test cases
            tests_code = self._generate_tests(entrypoint, data["tests"])
        else:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "No tests or test_code defined"},
            )

        # Run via sandbox
        from capability.sandbox import run_pytest
        result = run_pytest(
            solution_code=code,
            tests_code=tests_code,
            timeout_s=test_timeout,
        )

        # Parse pytest output
        tests_passed, tests_total, failures = self._parse_pytest_output(result.stdout + result.stderr)

        if result.timed_out:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "Test execution timed out", "timed_out": True},
            )

        if result.oom:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "Out of memory during test execution"},
            )

        score = tests_passed / tests_total if tests_total > 0 else 0.0

        return ScoreResult(
            passed=score == 1.0,
            score=score,
            details={
                "tests_passed": tests_passed,
                "tests_total": tests_total,
                "failures": failures,
                "stdout": result.stdout[:2000],
                "stderr": result.stderr[:2000],
            },
        )

    def _generate_tests(self, entrypoint: str, tests: list[dict]) -> str:
        """Generate pytest code from test case definitions."""
        lines = [f"from solution import {entrypoint}", "", ""]

        for i, test in enumerate(tests):
            lines.append(f"def test_case_{i}():")
            args = test.get("input", [])
            args_str = ", ".join(repr(a) for a in args)

            if "expect" in test:
                expected = repr(test["expect"])
                lines.append(f"    result = {entrypoint}({args_str})")
                lines.append(f"    assert result == {expected}, f\"Expected {expected}, got {{result}}\"")
            elif "expect_any" in test:
                allowed = test["expect_any"]
                lines.append(f"    result = {entrypoint}({args_str})")
                lines.append(f"    assert result in {repr(allowed)}, f\"Expected one of {allowed}, got {{result}}\"")
            elif "expect_type" in test:
                type_name = test["expect_type"]
                lines.append(f"    result = {entrypoint}({args_str})")
                lines.append(f"    assert isinstance(result, {type_name}), f\"Expected {type_name}, got {{type(result)}}\"")
            else:
                lines.append(f"    pass  # No assertion defined")

            lines.append("")

        return "\n".join(lines)

    def _parse_pytest_output(self, output: str) -> tuple[int, int, list[str]]:
        """Parse pytest output to extract pass/fail counts."""
        # Try to match pytest summary line like "4 passed" or "2 failed, 3 passed"
        passed = 0
        failed = 0
        failures = []

        passed_match = re.search(r"(\d+) passed", output)
        if passed_match:
            passed = int(passed_match.group(1))

        failed_match = re.search(r"(\d+) failed", output)
        if failed_match:
            failed = int(failed_match.group(1))

        # Extract failure details
        fail_sections = re.findall(r"FAILED (.+?) -", output)
        failures = fail_sections[:10]  # Cap at 10

        total = passed + failed
        if total == 0:
            # If we can't parse, check return code heuristic
            if "error" in output.lower() or "Error" in output:
                total = 1
                failed = 1
                failures = [output[:500]]

        return passed, total, failures
