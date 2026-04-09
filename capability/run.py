"""CLI entry point for capability benchmark."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from capability.config import (
    DEFAULT_JUDGE_MODEL, DEFAULT_JUDGE_PROVIDER,
    DEFAULT_ITERATIONS, DEFAULT_TEMPERATURE,
)
from capability.logging_util import (
    console, log_info, log_warn, log_err, log_success, progress_bar,
    RICH_AVAILABLE,
)


def print_summary(results: list[dict], aggregate: dict):
    """Print a summary table of benchmark results."""
    if RICH_AVAILABLE:
        from rich.table import Table
        table = Table(title="Capability Benchmark Results")
        table.add_column("Task", style="cyan")
        table.add_column("Category", style="blue")
        table.add_column("Score", justify="right")
        table.add_column("Pass", justify="center")
        table.add_column("Steps", justify="right")
        table.add_column("Tools", justify="right")
        table.add_column("Latency", justify="right")
        table.add_column("Cost", justify="right")

        for r in results:
            stats = r["stats"]
            # Get first iteration for step/tool counts
            it = r["iterations"][0] if r["iterations"] else {}
            score_str = f"{stats['score']['mean']:.2f}"
            pass_str = "[green]PASS[/green]" if stats["pass_rate"] == 1.0 else (
                "[yellow]PARTIAL[/yellow]" if stats["pass_rate"] > 0 else "[red]FAIL[/red]"
            )
            latency_str = f"{stats['latency_ms']['mean']:.0f}ms"
            cost = it.get("cost_usd")
            cost_str = f"${cost:.4f}" if cost else "-"

            table.add_row(
                r["task_id"],
                r["category"],
                score_str,
                pass_str,
                str(it.get("steps", "-")),
                str(it.get("tool_calls_made", "-")),
                latency_str,
                cost_str,
            )

        console.print(table)

        # Category summary
        console.print()
        cat_table = Table(title="Per-Category Summary")
        cat_table.add_column("Category", style="cyan")
        cat_table.add_column("Pass Rate", justify="right")
        cat_table.add_column("Mean Score", justify="right")
        cat_table.add_column("Tasks", justify="right")

        for cat, data in aggregate["per_category"].items():
            pass_pct = f"{data['pass_rate']*100:.0f}%"
            cat_table.add_row(cat, pass_pct, f"{data['mean_score']:.2f}", str(data["task_count"]))

        console.print(cat_table)

        # Overall
        overall = aggregate["overall"]
        console.print(f"\n[bold]Overall:[/bold] {overall['pass_rate']*100:.0f}% pass rate, "
                       f"score {overall['mean_score']:.2f}, "
                       f"{overall['total_tasks']} tasks, "
                       f"${overall.get('total_cost_usd', 0):.4f} total cost")
    else:
        print("\n=== Capability Benchmark Results ===\n")
        for r in results:
            stats = r["stats"]
            status = "PASS" if stats["pass_rate"] == 1.0 else "FAIL"
            print(f"  {r['task_id']:40s} {r['category']:15s} {stats['score']['mean']:.2f}  {status}")
        print(f"\nOverall: {aggregate['overall']['pass_rate']*100:.0f}% pass rate")


def main():
    parser = argparse.ArgumentParser(
        description="LLM Capability Benchmark — Evaluate model correctness on coding, agent, review, and reasoning tasks"
    )
    parser.add_argument(
        "--provider", "-p",
        required=True,
        choices=["anthropic", "ollama"],
        help="LLM provider to benchmark",
    )
    parser.add_argument(
        "--model", "-m",
        required=True,
        help="Model name (e.g. 'claude-sonnet-4-5' or 'qwen2.5:14b')",
    )
    parser.add_argument(
        "--category", "-c",
        nargs="+",
        choices=["coding", "agent", "code_review", "reasoning"],
        help="Task categories to run (default: all)",
    )
    parser.add_argument(
        "--task", "-t",
        nargs="+",
        help="Specific task IDs to run (e.g. coding/fib_memo)",
    )
    parser.add_argument(
        "--tools-impl",
        default="reference",
        help="Toolset name (default: reference)",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        help="Override max agent steps per task",
    )
    parser.add_argument(
        "--judge-provider",
        choices=["anthropic", "ollama"],
        default=DEFAULT_JUDGE_PROVIDER,
        help=f"Provider for LLM judge (default: {DEFAULT_JUDGE_PROVIDER})",
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help=f"Model for LLM judge (default: {DEFAULT_JUDGE_MODEL})",
    )
    parser.add_argument(
        "--no-judge-cache",
        action="store_true",
        help="Disable judge response caching",
    )
    parser.add_argument(
        "--output", "-o",
        help="Output file path (default: results/capability_<timestamp>.json)",
    )
    parser.add_argument(
        "--iterations", "-i",
        type=int,
        default=DEFAULT_ITERATIONS,
        help=f"Iterations per task (default: {DEFAULT_ITERATIONS})",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=f"Temperature for completions (default: {DEFAULT_TEMPERATURE})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Load tasks and print what would run, no API calls",
    )
    parser.add_argument(
        "--list-tasks",
        action="store_true",
        help="List all available tasks and exit",
    )
    parser.add_argument(
        "--list-tools",
        action="store_true",
        help="List tools in a toolset and exit",
    )
    parser.add_argument(
        "--list-toolsets",
        action="store_true",
        help="List registered toolsets and exit",
    )
    parser.add_argument(
        "--skip-invalid",
        action="store_true",
        help="Skip invalid task files instead of failing",
    )
    parser.add_argument(
        "--no-trace",
        action="store_true",
        help="Omit per-step trace from result JSON",
    )

    args = parser.parse_args()

    # --- List commands ---
    if args.list_toolsets:
        from capability.tools.registry import list_toolsets
        for name in list_toolsets():
            print(f"  {name}")
        return

    if args.list_tools:
        from capability.tools import get_toolset
        ts = get_toolset(args.tools_impl)
        for name in ts.list_tools():
            tool = ts.get(name)
            print(f"  {name}: {tool.spec.description}")
        return

    if args.list_tasks:
        from capability.tasks_loader import load_tasks, list_task_summaries
        tasks = load_tasks(skip_invalid=True)
        for t in list_task_summaries(tasks):
            print(f"  {t['id']:40s} [{t['category']}] {t['scoring']:15s} tools={t['tools']}")
        return

    # --- Load tasks ---
    from capability.tasks_loader import load_tasks
    tasks = load_tasks(
        categories=args.category,
        ids=args.task,
        skip_invalid=args.skip_invalid,
    )

    if not tasks:
        log_err("No tasks matched the filter criteria.")
        sys.exit(1)

    log_info(f"Loaded {len(tasks)} tasks")

    # --- Dry run ---
    if args.dry_run:
        console.rule("Dry Run")
        for t in tasks:
            log_info(f"  {t.id} [{t.category}] scoring={t.scoring.type} tools={t.tool_schemas} max_steps={t.max_steps}")
        log_info(f"Provider: {args.provider} / {args.model}")
        log_info(f"Toolset: {args.tools_impl}")
        log_info(f"Judge: {args.judge_provider} / {args.judge_model}")
        log_info(f"Iterations: {args.iterations}")
        return

    # --- Initialize provider ---
    from capability.providers import get_provider
    provider = get_provider(args.provider, args.model, temperature=args.temperature)
    log_success(f"Provider: {args.provider} / {args.model}")

    # --- Initialize toolset ---
    from capability.tools import get_toolset
    toolset = get_toolset(args.tools_impl)
    log_success(f"Toolset: {args.tools_impl} ({len(toolset)} tools)")

    # --- Build metadata ---
    from capability.sysinfo import get_system_info
    meta = get_system_info(
        provider=args.provider,
        model=args.model,
        tools_impl=args.tools_impl,
        judge_provider=args.judge_provider,
        judge_model=args.judge_model,
        task_count=len(tasks),
        iterations=args.iterations,
    )

    # --- Run benchmark ---
    from capability.agent import run_task
    from capability.scoring import get_scorer
    from capability.results_writer import (
        build_result_entry, build_iteration_result, save_results, compute_aggregate,
    )

    results = []

    console.rule("Running Capability Benchmark")

    with progress_bar() as progress:
        total = len(tasks) * args.iterations
        bar = progress.add_task(
            f"Benchmarking {len(tasks)} tasks × {args.iterations} iteration(s)",
            total=total,
        )

        for task in tasks:
            iteration_results = []

            # Override max_steps if specified
            if args.max_steps:
                task.max_steps = args.max_steps

            for iteration in range(args.iterations):
                # Fresh workspace
                workspace = Path(tempfile.mkdtemp(prefix=f"cap_{task.id.replace('/', '_')}_"))

                try:
                    # Run task
                    trace = run_task(task, provider, toolset, workspace)

                    # Score
                    scorer_kwargs = {}
                    if task.scoring.type in ("rubric_judge", "composite"):
                        scorer_kwargs["judge_provider"] = args.judge_provider
                        scorer_kwargs["judge_model"] = args.judge_model
                        scorer_kwargs["use_cache"] = not args.no_judge_cache

                    scorer = get_scorer(task.scoring.type, **scorer_kwargs)
                    score_result = scorer.score(task, trace, workspace)

                    # Count tool calls
                    tool_calls_count = sum(len(s.tool_calls) for s in trace.steps)

                    it_result = build_iteration_result(
                        score=score_result.score,
                        passed=score_result.passed,
                        latency_ms=trace.total_latency_ms,
                        input_tokens=trace.total_input_tokens,
                        output_tokens=trace.total_output_tokens,
                        cost_usd=trace.total_cost_usd,
                        steps=len(trace.steps),
                        tool_calls_made=tool_calls_count,
                        stop_reason=trace.stop_reason,
                        trace=trace.to_dict() if not args.no_trace else None,
                        raw_output=trace.final_text,
                        scoring_details=score_result.details,
                        judge={"reasoning": score_result.reasoning} if score_result.reasoning else None,
                    )
                    iteration_results.append(it_result)

                    # Log per-task status
                    status = "PASS" if score_result.passed else "FAIL"
                    log_info(f"  {task.id}: {status} (score={score_result.score:.2f}, {trace.total_latency_ms:.0f}ms)")

                except Exception as e:
                    log_err(f"  {task.id}: ERROR - {e}")
                    iteration_results.append(build_iteration_result(
                        score=0.0, passed=False, latency_ms=0, input_tokens=0,
                        output_tokens=0, cost_usd=None, steps=0, tool_calls_made=0,
                        stop_reason="error", trace=None, raw_output=None,
                        scoring_details={"error": str(e)},
                    ))
                finally:
                    # Cleanup workspace
                    import shutil
                    shutil.rmtree(workspace, ignore_errors=True)

                progress.update(bar, advance=1)

            result_entry = build_result_entry(task.id, task.category, iteration_results)
            results.append(result_entry)

    # --- Save and display ---
    output_path = save_results(
        meta=meta,
        results=results,
        output_file=Path(args.output) if args.output else None,
    )

    aggregate = compute_aggregate(results)
    console.rule("Results")
    print_summary(results, aggregate)
    log_success(f"\nResults saved to: {output_path}")


if __name__ == "__main__":
    main()
