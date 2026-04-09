# Capability Benchmark

Evaluate what LLMs can **do correctly** — coding tasks, agent tool-use, code review, and reasoning with structured output. Complements the throughput benchmark (`benchmark.py`) which measures *how fast* models generate tokens.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Pull the sandbox Docker image (required for coding/agent tasks)
docker pull python:3.12-slim

# Run all tasks against a local Ollama model
python -m capability.run --provider ollama --model qwen2.5:14b

# Run a specific category
python -m capability.run --provider ollama --model qwen2.5:14b --category coding

# Run against Anthropic frontier model
ANTHROPIC_API_KEY=sk-... python -m capability.run --provider anthropic --model claude-sonnet-4-5

# Dry run (see what would execute, no API calls)
python -m capability.run --provider ollama --model qwen2.5:14b --dry-run

# List available tasks
python -m capability.run --provider ollama --model x --list-tasks
```

## Requirements

- Python 3.10+
- **Docker** (required for code execution sandbox)
- Ollama running locally (`ollama serve`) for local models
- `ANTHROPIC_API_KEY` environment variable for Anthropic provider

## Task Categories

| Category | Count | Scoring | Description |
|----------|-------|---------|-------------|
| **coding** | 4 | Unit tests | Write functions validated by hidden pytest cases |
| **agent** | 4 | Tool trace | Multi-step tool-use tasks scored on behavior + final state |
| **code_review** | 4 | JSON schema + LLM judge | Read code, find bugs, output structured analysis |
| **reasoning** | 4 | JSON schema + exact/regex match | Constraint solving with structured JSON output |

## CLI Reference

```
python -m capability.run --provider {anthropic,ollama} --model MODEL [options]

Options:
  --category, -c      Filter: coding, agent, code_review, reasoning
  --task, -t          Specific task IDs (e.g. coding/fib_memo)
  --tools-impl        Toolset name (default: reference)
  --iterations, -i    Runs per task (default: 1)
  --temperature       Sampling temperature (default: 0.0)
  --judge-provider    LLM judge provider (default: ollama)
  --judge-model       LLM judge model (default: qwen2.5:14b)
  --no-judge-cache    Skip judge response cache
  --output, -o        Custom output path
  --max-steps         Override max agent turns per task
  --dry-run           Print plan without running
  --list-tasks        Show available tasks
  --list-tools        Show tools in the active toolset
  --list-toolsets     Show registered toolsets
  --skip-invalid      Skip invalid task files
  --no-trace          Omit step-by-step trace from results
```

## Adding Your Own Tools

1. Edit `capability/tools/mine/__init__.py`
2. Create a `ToolSet("mine")` and register your implementations
3. Run with `--tools-impl mine`

See `capability/tools/mine/__init__.py` for a documented example.

## Adding a Task

Create a YAML file in `capability/tasks/<category>/`:

```yaml
id: coding/my_task
category: coding
title: "My custom task"
prompt: "Write a function..."
tool_schemas: []
max_steps: 1
max_tokens: 1024
timeout_s: 30
scoring:
  type: unit_tests
  data:
    extract: code_block
    language: python
    entrypoint: my_function
    tests:
      - {input: [1], expect: 1}
tags: [custom]
```

## Docker Requirement

Docker is the **only** sandbox for executing model-generated code. This is a deliberate hard requirement for isolation. Tasks that involve code execution (`unit_tests` scoring, `run_python`/`run_shell` tools) will fail without Docker.

Containers run with: `--network none --memory 512m --cpus 1 --read-only`

## Judge Model

Code review tasks use an LLM-as-judge scorer. By default, this uses your local Ollama model. For higher-quality judging, use a frontier model:

```bash
python -m capability.run --provider ollama --model qwen2.5:14b \
  --judge-provider anthropic --judge-model claude-sonnet-4-5
```

Judge responses are cached in `capability/cache/judge/` (gitignored).
