"""Tool trace scorer: validate agent behavior via trace analysis and workspace assertions."""

import re
import glob as glob_module
from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.agent import RunTrace
from capability.tasks_loader import Task


class ToolTraceScorer(Scorer):
    """Score agent tasks by validating tool call traces and final workspace state."""

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        constraints_met = 0
        constraints_total = 0
        details = {"required": [], "forbidden": [], "final_state": [], "final_text": None}

        # Flatten all tool calls from all steps
        all_calls = []
        for step in trace.steps:
            for tc in step.tool_calls:
                all_calls.append(tc)

        # Check required calls
        for req in data.get("required_calls", []):
            constraints_total += 1
            result = self._check_required(req, all_calls)
            details["required"].append(result)
            if result["satisfied"]:
                constraints_met += 1

        # Check forbidden calls
        for forbid in data.get("forbidden_calls", []):
            constraints_total += 1
            result = self._check_forbidden(forbid, all_calls)
            details["forbidden"].append(result)
            if result["satisfied"]:
                constraints_met += 1

        # Check final_state assertions on workspace
        for assertion in data.get("final_state", []):
            constraints_total += 1
            result = self._check_final_state(assertion, workspace, trace)
            details["final_state"].append(result)
            if result["satisfied"]:
                constraints_met += 1

        # Check final_text_regex
        if "final_text_regex" in data:
            constraints_total += 1
            pattern = data["final_text_regex"]
            text = trace.final_text or ""
            matched = bool(re.search(pattern, text))
            details["final_text"] = {"pattern": pattern, "matched": matched}
            if matched:
                constraints_met += 1

        # Check final_text_contains_all
        if "final_text_contains_all" in data:
            text = (trace.final_text or "").lower()
            for keyword in data["final_text_contains_all"]:
                constraints_total += 1
                found = keyword.lower() in text
                details.setdefault("text_keywords", []).append({"keyword": keyword, "found": found})
                if found:
                    constraints_met += 1

        score = constraints_met / constraints_total if constraints_total > 0 else 0.0
        # Passed only if ALL constraints met
        has_forbidden_hit = any(not f["satisfied"] for f in details["forbidden"])
        passed = constraints_met == constraints_total and not has_forbidden_hit

        return ScoreResult(
            passed=passed,
            score=score,
            details=details,
        )

    def _check_required(self, req: dict, all_calls: list[dict]) -> dict:
        """Check a required_calls constraint."""
        tool_name = req["tool"]
        min_count = req.get("min_count", 1)
        max_count = req.get("max_count")
        args_contains = req.get("args_contains", {})
        args_regex = req.get("args_regex", {})

        matching = []
        for tc in all_calls:
            if tc["name"] != tool_name:
                continue
            # Check args_contains
            if args_contains:
                args = tc.get("args", {})
                match = all(
                    str(v) in str(args.get(k, ""))
                    for k, v in args_contains.items()
                )
                if not match:
                    continue
            # Check args_regex
            if args_regex:
                args = tc.get("args", {})
                match = all(
                    bool(re.search(pattern, str(args.get(k, ""))))
                    for k, pattern in args_regex.items()
                )
                if not match:
                    continue
            matching.append(tc)

        count = len(matching)
        satisfied = count >= min_count
        if max_count is not None and count > max_count:
            satisfied = False

        return {
            "tool": tool_name,
            "required_min": min_count,
            "actual_count": count,
            "satisfied": satisfied,
        }

    def _check_forbidden(self, forbid: dict, all_calls: list[dict]) -> dict:
        """Check a forbidden_calls constraint."""
        tool_name = forbid["tool"]
        args_regex = forbid.get("args_regex", {})

        for tc in all_calls:
            if tc["name"] != tool_name:
                continue
            if args_regex:
                args = tc.get("args", {})
                match = all(
                    bool(re.search(pattern, str(args.get(k, ""))))
                    for k, pattern in args_regex.items()
                )
                if match:
                    return {"tool": tool_name, "satisfied": False, "violation": tc}
            else:
                return {"tool": tool_name, "satisfied": False, "violation": tc}

        return {"tool": tool_name, "satisfied": True}

    def _check_final_state(self, assertion: dict, workspace: Path, trace: RunTrace) -> dict:
        """Check a final_state assertion on the workspace."""
        atype = assertion["type"]

        if atype == "grep_present":
            return self._check_grep(assertion, workspace, expect_present=True)
        elif atype == "grep_absent":
            return self._check_grep(assertion, workspace, expect_present=False)
        elif atype == "file_exists":
            path = workspace / assertion["path"]
            exists = path.exists()
            return {"type": atype, "path": assertion["path"], "satisfied": exists}
        elif atype == "kv_check":
            return self._check_kv(assertion, trace)
        elif atype == "python_assert":
            return self._check_python_assert(assertion, workspace)
        else:
            return {"type": atype, "satisfied": False, "error": f"Unknown assertion type: {atype}"}

    def _check_grep(self, assertion: dict, workspace: Path, expect_present: bool) -> dict:
        """Check grep_present / grep_absent."""
        pattern = assertion["pattern"]
        file_glob = assertion.get("glob", "**/*")
        min_matches = assertion.get("min_matches", 1) if expect_present else 0

        matches = 0
        for filepath in workspace.glob(file_glob):
            if not filepath.is_file():
                continue
            try:
                content = filepath.read_text(encoding="utf-8", errors="ignore")
                found = re.findall(pattern, content)
                matches += len(found)
            except Exception:
                continue

        if expect_present:
            satisfied = matches >= min_matches
        else:
            satisfied = matches == 0

        return {
            "type": "grep_present" if expect_present else "grep_absent",
            "pattern": pattern,
            "matches": matches,
            "satisfied": satisfied,
        }

    def _check_kv(self, assertion: dict, trace: RunTrace) -> dict:
        """Check KV store state from the trace's tool context."""
        # We need to reconstruct KV state from tool calls
        key = assertion["key"]
        contains_any = assertion.get("contains_any", [])

        # Look through tool calls for the last kv_set to this key
        last_value = None
        for step in trace.steps:
            for tc in step.tool_calls:
                if tc["name"] == "kv_set" and tc["args"].get("key") == key:
                    last_value = tc["args"].get("value", "")

        if last_value is None:
            return {"type": "kv_check", "key": key, "satisfied": False, "error": "Key never set"}

        if contains_any:
            found = any(str(v) in str(last_value) for v in contains_any)
            return {"type": "kv_check", "key": key, "value": last_value, "satisfied": found}

        return {"type": "kv_check", "key": key, "value": last_value, "satisfied": True}

    def _check_python_assert(self, assertion: dict, workspace: Path) -> dict:
        """Run a Python assertion script in the sandbox."""
        from capability.sandbox import run_python
        code = assertion["code"]
        result = run_python(code=code, workdir=workspace, timeout_s=15)
        satisfied = result.returncode == 0
        return {
            "type": "python_assert",
            "satisfied": satisfied,
            "stdout": result.stdout[:500],
            "stderr": result.stderr[:500],
        }
