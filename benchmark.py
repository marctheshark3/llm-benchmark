#!/usr/bin/env python3
"""
LLM Benchmark Suite — Ollama inference benchmarking tool.

Measures Time to First Token (TTFT), generation speed (tok/s),
and overall throughput across models on local hardware.
"""

import argparse
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: 'requests' package required. Install with: pip install requests")
    sys.exit(1)

try:
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
    from rich.panel import Panel
    from rich.text import Text
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

OLLAMA_BASE = "http://localhost:11434"
RESULTS_DIR = Path(__file__).parent / "results"
PROMPTS_FILE = Path(__file__).parent / "prompts.json"

console = Console() if RICH_AVAILABLE else None


def get_system_info():
    """Gather system metadata for benchmark results."""
    info = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hostname": platform.node(),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
    }

    # GPU info
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            info["gpu"] = result.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        info["gpu"] = "unknown"

    # Ollama version
    try:
        resp = requests.get(f"{OLLAMA_BASE}/api/version", timeout=5)
        if resp.ok:
            info["ollama_version"] = resp.json().get("version", "unknown")
    except requests.RequestException:
        info["ollama_version"] = "unknown"

    return info


def get_available_models():
    """Get list of models available in Ollama."""
    try:
        resp = requests.get(f"{OLLAMA_BASE}/api/tags", timeout=10)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        return {m["name"]: _format_size(m.get("size", 0)) for m in models}
    except requests.RequestException as e:
        print(f"ERROR: Cannot connect to Ollama at {OLLAMA_BASE}: {e}")
        sys.exit(1)


def _format_size(size_bytes):
    """Format bytes to human-readable size."""
    if size_bytes == 0:
        return "unknown"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def load_prompts(category_filter=None):
    """Load benchmark prompts from prompts.json."""
    with open(PROMPTS_FILE) as f:
        data = json.load(f)

    prompts = []
    for cat_name, cat_data in data["categories"].items():
        if category_filter and cat_name not in category_filter:
            continue
        for p in cat_data["prompts"]:
            prompts.append({
                "category": cat_name,
                "name": p["name"],
                "prompt": p["prompt"],
            })
    return prompts


def benchmark_single(model, prompt_text, max_tokens=512):
    """
    Run a single benchmark against Ollama's streaming API.

    Returns dict with TTFT, generation speed, overall TPS, and token counts.
    """
    payload = {
        "model": model,
        "prompt": prompt_text,
        "stream": True,
        "options": {
            "num_predict": max_tokens,
        }
    }

    start_time = time.perf_counter()
    first_token_time = None
    generated_text = ""
    token_count = 0
    server_metrics = {}

    try:
        with requests.post(
            f"{OLLAMA_BASE}/api/generate",
            json=payload,
            stream=True,
            timeout=300
        ) as resp:
            resp.raise_for_status()

            for line in resp.iter_lines():
                if not line:
                    continue

                chunk = json.loads(line)

                if "response" in chunk and chunk["response"]:
                    if first_token_time is None:
                        first_token_time = time.perf_counter()
                    generated_text += chunk["response"]
                    token_count += 1

                # Final chunk contains server-side metrics
                if chunk.get("done", False):
                    server_metrics = {
                        "prompt_eval_count": chunk.get("prompt_eval_count", 0),
                        "prompt_eval_duration_ns": chunk.get("prompt_eval_duration", 0),
                        "eval_count": chunk.get("eval_count", 0),
                        "eval_duration_ns": chunk.get("eval_duration", 0),
                        "total_duration_ns": chunk.get("total_duration", 0),
                        "load_duration_ns": chunk.get("load_duration", 0),
                    }

    except requests.RequestException as e:
        return {"error": str(e)}

    end_time = time.perf_counter()

    if first_token_time is None:
        return {"error": "No tokens generated"}

    # Client-side measurements
    ttft_ms = (first_token_time - start_time) * 1000
    total_time_s = end_time - start_time
    gen_time_s = end_time - first_token_time

    # Server-side measurements (more precise)
    prompt_tokens = server_metrics.get("prompt_eval_count", 0)
    output_tokens = server_metrics.get("eval_count", token_count)
    eval_dur_s = server_metrics.get("eval_duration_ns", 0) / 1e9
    prompt_eval_dur_s = server_metrics.get("prompt_eval_duration_ns", 0) / 1e9

    # Use server metrics when available, fall back to client measurements
    if eval_dur_s > 0 and output_tokens > 0:
        generation_tps = output_tokens / eval_dur_s
    elif gen_time_s > 0:
        generation_tps = output_tokens / gen_time_s
    else:
        generation_tps = 0

    if prompt_eval_dur_s > 0 and prompt_tokens > 0:
        prefill_tps = prompt_tokens / prompt_eval_dur_s
    else:
        prefill_tps = 0

    total_tokens = prompt_tokens + output_tokens
    overall_tps = total_tokens / total_time_s if total_time_s > 0 else 0

    return {
        "ttft_ms": round(ttft_ms, 2),
        "generation_tps": round(generation_tps, 2),
        "prefill_tps": round(prefill_tps, 2),
        "overall_tps": round(overall_tps, 2),
        "total_latency_ms": round(total_time_s * 1000, 2),
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "gen_time_s": round(gen_time_s, 3),
        "server_metrics": server_metrics,
    }


def compute_stats(iterations):
    """Compute aggregate statistics across iterations."""
    metrics = ["ttft_ms", "generation_tps", "prefill_tps", "overall_tps", "total_latency_ms"]
    stats = {}

    for metric in metrics:
        values = [it[metric] for it in iterations if metric in it and it[metric] is not None]
        if not values:
            stats[metric] = {"mean": 0, "median": 0, "p95": 0, "std": 0, "min": 0, "max": 0}
            continue

        sorted_vals = sorted(values)
        p95_idx = int(len(sorted_vals) * 0.95)
        p95_idx = min(p95_idx, len(sorted_vals) - 1)

        stats[metric] = {
            "mean": round(statistics.mean(values), 2),
            "median": round(statistics.median(values), 2),
            "p95": round(sorted_vals[p95_idx], 2),
            "std": round(statistics.stdev(values), 2) if len(values) > 1 else 0,
            "min": round(min(values), 2),
            "max": round(max(values), 2),
        }

    return stats


def warmup_model(model):
    """Send a short warmup request to load the model into memory."""
    if console:
        console.print(f"  [dim]Warming up {model}...[/dim]")
    else:
        print(f"  Warming up {model}...")

    try:
        payload = {"model": model, "prompt": "Hi", "stream": False, "options": {"num_predict": 1}}
        requests.post(f"{OLLAMA_BASE}/api/generate", json=payload, timeout=120)
    except requests.RequestException:
        pass  # Best effort warmup


def run_benchmark(models, prompts, iterations=3, warmup=True):
    """Run the full benchmark suite."""
    available = get_available_models()
    results = []

    # Filter to available models
    valid_models = []
    for m in models:
        if m in available:
            valid_models.append(m)
        else:
            # Try partial match
            matches = [a for a in available if m in a]
            if matches:
                valid_models.append(matches[0])
                if console:
                    console.print(f"  [yellow]Matched '{m}' → '{matches[0]}'[/yellow]")
            else:
                if console:
                    console.print(f"  [red]Model '{m}' not found, skipping[/red]")
                else:
                    print(f"  Model '{m}' not found, skipping")

    if not valid_models:
        print("ERROR: No valid models to benchmark")
        sys.exit(1)

    total_runs = len(valid_models) * len(prompts) * iterations

    if console and RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=40),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Benchmarking", total=total_runs)

            for model in valid_models:
                if warmup:
                    warmup_model(model)

                for prompt_data in prompts:
                    iter_results = []

                    for i in range(iterations):
                        progress.update(
                            task,
                            description=f"[cyan]{model}[/cyan] | {prompt_data['category']}/{prompt_data['name']} [{i+1}/{iterations}]"
                        )

                        result = benchmark_single(model, prompt_data["prompt"])

                        if "error" not in result:
                            iter_results.append(result)
                        else:
                            progress.console.print(
                                f"  [red]Error: {result['error']}[/red]"
                            )

                        progress.advance(task)

                    if iter_results:
                        results.append({
                            "model": model,
                            "model_size": available.get(model, "unknown"),
                            "prompt_category": prompt_data["category"],
                            "prompt_name": prompt_data["name"],
                            "prompt_tokens": iter_results[0].get("prompt_tokens", 0),
                            "output_tokens": iter_results[0].get("output_tokens", 0),
                            "iterations": iter_results,
                            "stats": compute_stats(iter_results),
                        })
    else:
        run_count = 0
        for model in valid_models:
            if warmup:
                warmup_model(model)

            for prompt_data in prompts:
                iter_results = []

                for i in range(iterations):
                    run_count += 1
                    print(f"  [{run_count}/{total_runs}] {model} | {prompt_data['category']}/{prompt_data['name']} [{i+1}/{iterations}]")

                    result = benchmark_single(model, prompt_data["prompt"])

                    if "error" not in result:
                        iter_results.append(result)
                    else:
                        print(f"    Error: {result['error']}")

                if iter_results:
                    results.append({
                        "model": model,
                        "model_size": available.get(model, "unknown"),
                        "prompt_category": prompt_data["category"],
                        "prompt_name": prompt_data["name"],
                        "prompt_tokens": iter_results[0].get("prompt_tokens", 0),
                        "output_tokens": iter_results[0].get("output_tokens", 0),
                        "iterations": iter_results,
                        "stats": compute_stats(iter_results),
                    })

    return results


def print_summary(results):
    """Print a formatted summary table of results."""
    if not results:
        print("No results to display.")
        return

    if console and RICH_AVAILABLE:
        table = Table(title="Benchmark Results Summary", show_lines=True)
        table.add_column("Model", style="cyan", no_wrap=True)
        table.add_column("Category", style="magenta")
        table.add_column("Prompt", style="white")
        table.add_column("TTFT (ms)", justify="right", style="yellow")
        table.add_column("Prefill\n(tok/s)", justify="right", style="green")
        table.add_column("Gen Speed\n(tok/s)", justify="right", style="green")
        table.add_column("Overall\n(tok/s)", justify="right", style="blue")
        table.add_column("Latency\n(ms)", justify="right", style="red")

        for r in results:
            s = r["stats"]
            table.add_row(
                r["model"],
                r["prompt_category"],
                r["prompt_name"],
                f"{s['ttft_ms']['mean']:.1f}",
                f"{s['prefill_tps']['mean']:.1f}",
                f"{s['generation_tps']['mean']:.1f}",
                f"{s['overall_tps']['mean']:.1f}",
                f"{s['total_latency_ms']['mean']:.0f}",
            )

        console.print()
        console.print(table)

        # Model-level aggregates
        model_stats = {}
        for r in results:
            m = r["model"]
            if m not in model_stats:
                model_stats[m] = {"ttft": [], "prefill": [], "gen": [], "overall": []}
            model_stats[m]["ttft"].append(r["stats"]["ttft_ms"]["mean"])
            model_stats[m]["prefill"].append(r["stats"]["prefill_tps"]["mean"])
            model_stats[m]["gen"].append(r["stats"]["generation_tps"]["mean"])
            model_stats[m]["overall"].append(r["stats"]["overall_tps"]["mean"])

        agg_table = Table(title="Model Averages (across all prompts)", show_lines=True)
        agg_table.add_column("Model", style="cyan bold", no_wrap=True)
        agg_table.add_column("Avg TTFT (ms)", justify="right", style="yellow")
        agg_table.add_column("Avg Prefill (tok/s)", justify="right", style="green")
        agg_table.add_column("Avg Gen (tok/s)", justify="right", style="green")
        agg_table.add_column("Avg Overall (tok/s)", justify="right", style="blue")

        for m, s in model_stats.items():
            agg_table.add_row(
                m,
                f"{statistics.mean(s['ttft']):.1f}",
                f"{statistics.mean(s['prefill']):.1f}",
                f"{statistics.mean(s['gen']):.1f}",
                f"{statistics.mean(s['overall']):.1f}",
            )

        console.print()
        console.print(agg_table)
    else:
        print("\n=== Benchmark Results ===")
        for r in results:
            s = r["stats"]
            print(f"\n{r['model']} | {r['prompt_category']}/{r['prompt_name']}")
            print(f"  TTFT: {s['ttft_ms']['mean']:.1f}ms | Prefill: {s['prefill_tps']['mean']:.1f} tok/s | Gen: {s['generation_tps']['mean']:.1f} tok/s | Overall: {s['overall_tps']['mean']:.1f} tok/s")


def save_results(meta, results, output_file=None):
    """Save results to a JSON file."""
    RESULTS_DIR.mkdir(exist_ok=True)

    if output_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = RESULTS_DIR / f"benchmark_{timestamp}.json"
    else:
        output_file = Path(output_file)

    data = {
        "meta": meta,
        "results": results,
    }

    with open(output_file, "w") as f:
        json.dump(data, f, indent=2)

    return output_file


def main():
    parser = argparse.ArgumentParser(
        description="LLM Benchmark Suite — Measure Ollama model inference performance"
    )
    parser.add_argument(
        "--models", "-m",
        nargs="+",
        help="Models to benchmark (default: all available non-embedding models)"
    )
    parser.add_argument(
        "--category", "-c",
        nargs="+",
        help="Prompt categories to test (default: all)"
    )
    parser.add_argument(
        "--iterations", "-i",
        type=int,
        default=3,
        help="Number of iterations per prompt (default: 3)"
    )
    parser.add_argument(
        "--max-tokens", "-t",
        type=int,
        default=512,
        help="Maximum tokens to generate per prompt (default: 512)"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output file path (default: results/benchmark_<timestamp>.json)"
    )
    parser.add_argument(
        "--no-warmup",
        action="store_true",
        help="Skip model warmup before benchmarking"
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        help="List available Ollama models and exit"
    )
    parser.add_argument(
        "--list-prompts",
        action="store_true",
        help="List available benchmark prompts and exit"
    )

    args = parser.parse_args()

    # List models
    if args.list_models:
        available = get_available_models()
        print("Available Ollama models:")
        for name, size in sorted(available.items()):
            print(f"  {name} ({size})")
        return

    # List prompts
    if args.list_prompts:
        prompts = load_prompts()
        print("Available benchmark prompts:")
        for p in prompts:
            print(f"  [{p['category']}] {p['name']}")
        return

    # Banner
    if console and RICH_AVAILABLE:
        banner = Text("LLM Benchmark Suite", style="bold cyan")
        console.print(Panel(banner, border_style="cyan"))
        console.print()
    else:
        print("=" * 40)
        print("  LLM Benchmark Suite")
        print("=" * 40)

    # Get models
    available = get_available_models()

    if args.models:
        models = args.models
    else:
        # Skip embedding models by default
        skip_patterns = ["embed", "embedding"]
        models = [
            m for m in available
            if not any(p in m.lower() for p in skip_patterns)
        ]

    if not models:
        print("No models to benchmark. Use --models to specify models.")
        return

    # Load prompts
    prompts = load_prompts(args.category)
    if not prompts:
        print("No prompts found. Check prompts.json and --category filter.")
        return

    if console:
        console.print(f"[bold]Models:[/bold] {', '.join(models)}")
        console.print(f"[bold]Prompts:[/bold] {len(prompts)} across {len(set(p['category'] for p in prompts))} categories")
        console.print(f"[bold]Iterations:[/bold] {args.iterations}")
        console.print(f"[bold]Total runs:[/bold] {len(models) * len(prompts) * args.iterations}")
        console.print()
    else:
        print(f"Models: {', '.join(models)}")
        print(f"Prompts: {len(prompts)}")
        print(f"Iterations: {args.iterations}")
        print()

    # Get system info
    meta = get_system_info()

    # Run benchmarks
    results = run_benchmark(
        models, prompts,
        iterations=args.iterations,
        warmup=not args.no_warmup
    )

    # Display results
    print_summary(results)

    # Save results
    output_file = save_results(meta, results, args.output)
    if console:
        console.print(f"\n[green]Results saved to:[/green] {output_file}")
    else:
        print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()
