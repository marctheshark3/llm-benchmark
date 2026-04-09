"""Configuration and paths for the capability benchmark."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
RESULTS_DIR = REPO_ROOT / "results"
TASKS_DIR = Path(__file__).parent / "tasks"
FIXTURES_DIR = TASKS_DIR / "fixtures"
CACHE_DIR = Path(__file__).parent / "cache"
JUDGE_CACHE_DIR = CACHE_DIR / "judge"

CAPABILITY_RESULTS_PREFIX = "capability_"

OLLAMA_BASE = os.environ.get("OLLAMA_BASE", "http://localhost:11434")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

DEFAULT_JUDGE_PROVIDER = "ollama"
DEFAULT_JUDGE_MODEL = os.environ.get("CAPABILITY_JUDGE_MODEL", "qwen2.5:14b")

DEFAULT_MAX_TOKENS = 1024
DEFAULT_TEMPERATURE = 0.0
DEFAULT_TIMEOUT_S = 60
DEFAULT_MAX_STEPS = 1
DEFAULT_ITERATIONS = 1

DOCKER_IMAGE = "python:3.12-slim"
DOCKER_MEMORY_LIMIT = "512m"
DOCKER_CPUS = "1"
