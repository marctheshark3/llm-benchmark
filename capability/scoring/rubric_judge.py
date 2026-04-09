"""LLM-as-judge scorer with content-hash caching."""

import hashlib
import json
from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.agent import RunTrace
from capability.tasks_loader import Task
from capability.config import JUDGE_CACHE_DIR


TEMPLATES_DIR = Path(__file__).parent / "rubric_templates"


class RubricJudgeScorer(Scorer):
    """Score using an LLM judge with a rubric template."""

    def __init__(self, judge_provider=None, judge_model=None, use_cache=True, **kwargs):
        self._judge_provider = judge_provider
        self._judge_model = judge_model
        self._use_cache = use_cache

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        candidate_text = trace.final_text or ""

        if not candidate_text:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "No output to judge"},
            )

        # Build judge prompt
        template_name = data.get("judge_prompt_template", "general_rubric_v1")
        template_path = TEMPLATES_DIR / f"{template_name}.txt"
        if not template_path.exists():
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": f"Judge template not found: {template_name}"},
            )

        template = template_path.read_text()
        must_identify = data.get("must_identify", [])
        nice_to_have = data.get("nice_to_have", [])
        must_not = data.get("must_not", [])

        judge_prompt = template.format(
            task_prompt=task.prompt,
            candidate_response=candidate_text,
            must_identify="\n".join(f"- {m}" for m in must_identify) or "(none)",
            nice_to_have="\n".join(f"- {n}" for n in nice_to_have) or "(none)",
            must_not="\n".join(f"- {m}" for m in must_not) or "(none)",
        )

        # Check cache
        cache_key = self._cache_key(judge_prompt)
        if self._use_cache:
            cached = self._read_cache(cache_key)
            if cached is not None:
                return cached

        # Call judge
        try:
            judge_result = self._call_judge(judge_prompt)
        except Exception as e:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": f"Judge call failed: {e}"},
            )

        result = ScoreResult(
            passed=judge_result.get("passed", False),
            score=judge_result.get("score", 0.0),
            details={
                "hits": judge_result.get("hits", []),
                "misses": judge_result.get("misses", []),
            },
            reasoning=judge_result.get("reasoning", ""),
        )

        # Write cache
        if self._use_cache:
            self._write_cache(cache_key, result)

        return result

    def _call_judge(self, prompt: str) -> dict:
        """Call the judge LLM provider."""
        from capability.providers import get_provider
        from capability.providers.base import Message, TextBlock

        provider_name = self._judge_provider or "ollama"
        model = self._judge_model or "qwen2.5:14b"

        provider = get_provider(provider_name, model)

        system = (
            "You are a code review judge. Evaluate the candidate's response against "
            "the rubric. Output ONLY a JSON object with fields: "
            '"score" (float 0.0-1.0), "passed" (bool), "reasoning" (str), '
            '"hits" (list of identified items), "misses" (list of missed items). '
            "No other text."
        )

        result = provider.complete(
            messages=[Message(role="user", content=[TextBlock(text=prompt)])],
            system=system,
            max_tokens=1024,
            temperature=0.0,
        )

        # Parse judge response
        from capability.scoring.extractors import extract_json
        text = ""
        for block in result.message.content:
            if hasattr(block, "text"):
                text += block.text

        parsed = extract_json(text)
        if parsed is None:
            return {"score": 0.0, "passed": False, "reasoning": f"Could not parse judge output: {text[:500]}"}

        return parsed

    def _cache_key(self, prompt: str) -> str:
        """Generate a cache key from the judge prompt."""
        h = hashlib.sha256(prompt.encode()).hexdigest()
        return h

    def _read_cache(self, key: str) -> ScoreResult | None:
        """Read a cached judge result."""
        cache_file = JUDGE_CACHE_DIR / f"{key}.json"
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text())
                return ScoreResult(
                    passed=data["passed"],
                    score=data["score"],
                    details=data.get("details", {}),
                    reasoning=data.get("reasoning"),
                )
            except Exception:
                return None
        return None

    def _write_cache(self, key: str, result: ScoreResult) -> None:
        """Write a judge result to cache."""
        JUDGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file = JUDGE_CACHE_DIR / f"{key}.json"
        data = {
            "passed": result.passed,
            "score": result.score,
            "details": result.details,
            "reasoning": result.reasoning,
        }
        cache_file.write_text(json.dumps(data, indent=2))
