# LLM Benchmark Suite

Local LLM inference benchmarking tool with a neon-themed visual dashboard. Measures **prefill speed**, **generation throughput**, **time to first token (TTFT)**, and **overall tokens/sec** across Ollama models on your hardware.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run benchmarks (all models, all prompts)
python benchmark.py

# Or target specific models
python benchmark.py --models qwen2.5:7b qwen2.5:3b --iterations 5

# Launch dashboard
python server.py
# Open http://localhost:8080
```

## Benchmark CLI

```
python benchmark.py [options]

Options:
  --models, -m       Models to benchmark (default: all non-embedding models)
  --category, -c     Prompt categories: short_qa, reasoning, code, creative, summarization, instruction
  --iterations, -i   Runs per prompt (default: 3)
  --max-tokens, -t   Max output tokens (default: 512)
  --output, -o       Output file path
  --no-warmup        Skip model warmup
  --list-models      Show available Ollama models
  --list-prompts     Show benchmark prompts
```

## Metrics

| Metric | Description |
|--------|-------------|
| **TTFT** | Time to First Token — measures prefill/prompt processing latency |
| **Prefill TPS** | Prompt tokens processed per second (from Ollama server metrics) |
| **Generation TPS** | Output tokens generated per second |
| **Overall TPS** | Total tokens (input + output) per total wall time |
| **Total Latency** | End-to-end request time |

## Dashboard

The Neon Observatory dashboard includes:

- **Speed Gauges** — animated speedometers per model
- **Token Derby** — racing bar comparison
- **Model DNA** — radar chart multi-metric profiles
- **Performance Matrix** — category heatmap
- **TTFT vs Gen Speed** — scatter plot with quadrant analysis
- **Performance Timeline** — sparklines across multiple runs

### Features
- Toggle models on/off
- Filter by prompt category
- Switch between metrics
- Compare across benchmark runs
- Sample data mode for previewing without running benchmarks

## Tech Stack

- **Benchmark:** Python + `requests` + `rich`
- **Dashboard:** Vanilla HTML/CSS/JS + D3.js v7
- **Server:** Python stdlib `http.server`
- **No npm packages** — zero supply-chain dependencies

## Capability Benchmark

In addition to throughput benchmarking, this suite includes a **capability benchmark** that measures what models can *do correctly*:

- **Coding** — write functions validated by hidden unit tests
- **Agent tool-use** — multi-step tasks requiring tool calls to reach a goal
- **Code review** — find bugs and security issues in code snippets
- **Reasoning** — constraint solving with structured JSON output

```bash
# Run capability benchmark against a local model
python -m capability.run --provider ollama --model qwen2.5:14b

# Or against Anthropic frontier models
ANTHROPIC_API_KEY=sk-... python -m capability.run --provider anthropic --model claude-sonnet-4-5
```

Requires Docker for code execution sandbox. See [`capability/README.md`](capability/README.md) for full docs.

## Requirements

- Python 3.8+ (throughput benchmark) / Python 3.10+ (capability benchmark)
- Ollama running locally (`ollama serve`)
- Docker (required for capability benchmark code execution)
- A modern browser for the dashboard
