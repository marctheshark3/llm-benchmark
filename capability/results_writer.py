"""Result serialization and statistics computation."""

import json
import statistics
from datetime import datetime
from pathlib import Path

from capability.config import RESULTS_DIR, CAPABILITY_RESULTS_PREFIX


def compute_stats(values: list[float]) -> dict:
    """Compute summary statistics for a list of values.

    Mirrors the shape from benchmark.py:219-243 for dashboard compatibility.
    """
    if not values:
        return {"mean": 0, "median": 0, "p95": 0, "std": 0, "min": 0, "max": 0}

    sorted_vals = sorted(values)
    n = len(sorted_vals)
    p95_idx = int(n * 0.95)
    if p95_idx >= n:
        p95_idx = n - 1

    return {
        "mean": round(statistics.mean(values), 4),
        "median": round(statistics.median(values), 4),
        "p95": round(sorted_vals[p95_idx], 4),
        "std": round(statistics.stdev(values), 4) if n > 1 else 0,
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def build_result_entry(task_id: str, category: str, iteration_results: list[dict]) -> dict:
    """Build a single result entry for a task."""
    scores = [r["score"] for r in iteration_results]
    latencies = [r["latency_ms"] for r in iteration_results]
    pass_count = sum(1 for r in iteration_results if r["passed"])

    return {
        "task_id": task_id,
        "category": category,
        "iterations": iteration_results,
        "stats": {
            "score": compute_stats(scores),
            "latency_ms": compute_stats(latencies),
            "pass_rate": pass_count / len(iteration_results) if iteration_results else 0.0,
        },
    }


def build_iteration_result(
    score: float,
    passed: bool,
    latency_ms: float,
    input_tokens: int,
    output_tokens: int,
    cost_usd: float | None,
    steps: int,
    tool_calls_made: int,
    stop_reason: str,
    trace: dict | None,
    raw_output: str | None,
    scoring_details: dict,
    judge: dict | None = None,
) -> dict:
    """Build a single iteration result dict."""
    return {
        "score": score,
        "passed": passed,
        "latency_ms": round(latency_ms, 2),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(cost_usd, 6) if cost_usd else None,
        "steps": steps,
        "tool_calls_made": tool_calls_made,
        "stop_reason": stop_reason,
        "trace": trace,
        "raw_output": raw_output[:5000] if raw_output else None,
        "scoring_details": scoring_details,
        "judge": judge,
    }


def compute_aggregate(results: list[dict]) -> dict:
    """Compute per-category and overall aggregates."""
    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {"scores": [], "pass_rates": []}
        categories[cat]["scores"].append(r["stats"]["score"]["mean"])
        categories[cat]["pass_rates"].append(r["stats"]["pass_rate"])

    per_category = {}
    all_scores = []
    all_pass_rates = []
    total_cost = 0.0

    for cat, data in categories.items():
        mean_score = statistics.mean(data["scores"]) if data["scores"] else 0.0
        pass_rate = statistics.mean(data["pass_rates"]) if data["pass_rates"] else 0.0
        per_category[cat] = {
            "pass_rate": round(pass_rate, 4),
            "mean_score": round(mean_score, 4),
            "task_count": len(data["scores"]),
        }
        all_scores.extend(data["scores"])
        all_pass_rates.extend(data["pass_rates"])

    for r in results:
        for it in r.get("iterations", []):
            if it.get("cost_usd"):
                total_cost += it["cost_usd"]

    overall_pass_rate = statistics.mean(all_pass_rates) if all_pass_rates else 0.0
    overall_score = statistics.mean(all_scores) if all_scores else 0.0

    return {
        "per_category": per_category,
        "overall": {
            "pass_rate": round(overall_pass_rate, 4),
            "mean_score": round(overall_score, 4),
            "total_tasks": len(results),
            "total_cost_usd": round(total_cost, 6),
        },
    }


def save_results(meta: dict, results: list[dict], output_file: Path | None = None) -> Path:
    """Save benchmark results to JSON.

    Mirrors benchmark.py:440-458.
    """
    RESULTS_DIR.mkdir(exist_ok=True)

    if output_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = RESULTS_DIR / f"{CAPABILITY_RESULTS_PREFIX}{timestamp}.json"
    else:
        output_file = Path(output_file)

    aggregate = compute_aggregate(results)

    data = {
        "meta": meta,
        "results": results,
        "aggregate": aggregate,
    }

    with open(output_file, "w") as f:
        json.dump(data, f, indent=2, default=str)

    return output_file
