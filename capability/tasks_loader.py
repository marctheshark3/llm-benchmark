"""Task definitions and YAML loader for capability benchmarks."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from capability.config import TASKS_DIR
from capability.logging_util import log_warn


@dataclass
class ScoringSpec:
    """Scoring configuration for a task."""
    type: str  # exact_match, regex_match, json_schema, unit_tests, tool_trace, rubric_judge, composite
    data: dict = field(default_factory=dict)
    weight: float = 1.0


@dataclass
class Task:
    """A benchmark task definition."""
    id: str
    category: str
    title: str
    prompt: str
    system: str | None = None
    tool_schemas: list[str] = field(default_factory=list)
    max_steps: int = 1
    timeout_s: int = 60
    max_tokens: int = 1024
    scoring: ScoringSpec = field(default_factory=lambda: ScoringSpec(type="exact_match"))
    tags: list[str] = field(default_factory=list)
    workspace_fixture: str | None = None
    http_fixtures: dict | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        """Parse a Task from a raw YAML dict."""
        required = {"id", "category", "title", "prompt", "scoring"}
        missing = required - set(data.keys())
        if missing:
            raise ValueError(f"Task is missing required fields: {missing}")

        known_fields = {
            "id", "category", "title", "prompt", "system", "tool_schemas",
            "max_steps", "timeout_s", "max_tokens", "scoring", "tags",
            "workspace_fixture", "http_fixtures",
        }
        unknown = set(data.keys()) - known_fields
        if unknown:
            log_warn(f"Task {data.get('id', '?')}: unknown fields {unknown} (ignored)")

        scoring_raw = data["scoring"]
        if isinstance(scoring_raw, dict):
            scoring = ScoringSpec(
                type=scoring_raw["type"],
                data=scoring_raw.get("data", {}),
                weight=scoring_raw.get("weight", 1.0),
            )
        else:
            raise ValueError(f"Task {data['id']}: 'scoring' must be a dict")

        return cls(
            id=data["id"],
            category=data["category"],
            title=data["title"],
            prompt=data["prompt"],
            system=data.get("system"),
            tool_schemas=data.get("tool_schemas", []),
            max_steps=data.get("max_steps", 1),
            timeout_s=data.get("timeout_s", 60),
            max_tokens=data.get("max_tokens", 1024),
            scoring=scoring,
            tags=data.get("tags", []),
            workspace_fixture=data.get("workspace_fixture"),
            http_fixtures=data.get("http_fixtures"),
        )


def load_tasks(
    categories: list[str] | None = None,
    ids: list[str] | None = None,
    tasks_dir: Path | None = None,
    skip_invalid: bool = False,
) -> list[Task]:
    """Load tasks from YAML files.

    Args:
        categories: If set, only load tasks in these categories.
        ids: If set, only load tasks with these IDs.
        tasks_dir: Override the default tasks directory.
        skip_invalid: If True, skip invalid task files with a warning instead of raising.
    """
    root = tasks_dir or TASKS_DIR
    tasks = []
    yaml_files = sorted(root.rglob("*.yaml"))

    if not yaml_files:
        raise FileNotFoundError(f"No task YAML files found in {root}")

    for path in yaml_files:
        # Skip fixture directories
        if "fixtures" in path.parts:
            continue
        try:
            with open(path) as f:
                data = yaml.safe_load(f)
            if not isinstance(data, dict):
                raise ValueError(f"Expected a dict, got {type(data).__name__}")
            task = Task.from_dict(data)

            # Filter by category
            if categories and task.category not in categories:
                continue
            # Filter by ID
            if ids and task.id not in ids:
                continue

            tasks.append(task)
        except Exception as e:
            if skip_invalid:
                log_warn(f"Skipping invalid task {path}: {e}")
            else:
                raise ValueError(f"Error loading task from {path}: {e}") from e

    tasks.sort(key=lambda t: t.id)
    return tasks


def list_task_summaries(tasks: list[Task]) -> list[dict]:
    """Return a summary of each task for display."""
    return [
        {
            "id": t.id,
            "category": t.category,
            "title": t.title,
            "scoring": t.scoring.type,
            "tools": t.tool_schemas,
            "max_steps": t.max_steps,
        }
        for t in tasks
    ]
