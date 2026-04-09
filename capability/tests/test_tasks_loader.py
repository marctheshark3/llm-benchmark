"""Tests for task YAML loader."""

import pytest
import tempfile
from pathlib import Path

import yaml

from capability.tasks_loader import Task, ScoringSpec, load_tasks


def _write_task(tmpdir: Path, filename: str, data: dict):
    path = tmpdir / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.dump(data))
    return path


def test_load_valid_task(tmp_path):
    data = {
        "id": "test/hello",
        "category": "coding",
        "title": "Hello task",
        "prompt": "Write hello world",
        "scoring": {"type": "exact_match", "data": {"expected": "hello"}},
    }
    _write_task(tmp_path, "coding/hello.yaml", data)
    tasks = load_tasks(tasks_dir=tmp_path)
    assert len(tasks) == 1
    assert tasks[0].id == "test/hello"
    assert tasks[0].scoring.type == "exact_match"


def test_missing_required_fields(tmp_path):
    data = {"id": "bad", "category": "coding"}  # missing title, prompt, scoring
    _write_task(tmp_path, "bad.yaml", data)
    with pytest.raises(ValueError, match="missing required fields"):
        load_tasks(tasks_dir=tmp_path)


def test_skip_invalid(tmp_path):
    bad_data = {"id": "bad"}
    good_data = {
        "id": "test/good",
        "category": "coding",
        "title": "Good",
        "prompt": "Do something",
        "scoring": {"type": "exact_match", "data": {}},
    }
    _write_task(tmp_path, "bad.yaml", bad_data)
    _write_task(tmp_path, "coding/good.yaml", good_data)
    tasks = load_tasks(tasks_dir=tmp_path, skip_invalid=True)
    assert len(tasks) == 1
    assert tasks[0].id == "test/good"


def test_filter_by_category(tmp_path):
    for cat in ["coding", "agent"]:
        data = {
            "id": f"{cat}/t1",
            "category": cat,
            "title": f"{cat} task",
            "prompt": "test",
            "scoring": {"type": "exact_match", "data": {}},
        }
        _write_task(tmp_path, f"{cat}/t1.yaml", data)
    tasks = load_tasks(tasks_dir=tmp_path, categories=["coding"])
    assert len(tasks) == 1
    assert tasks[0].category == "coding"


def test_filter_by_id(tmp_path):
    for i in range(3):
        data = {
            "id": f"coding/t{i}",
            "category": "coding",
            "title": f"Task {i}",
            "prompt": "test",
            "scoring": {"type": "exact_match", "data": {}},
        }
        _write_task(tmp_path, f"coding/t{i}.yaml", data)
    tasks = load_tasks(tasks_dir=tmp_path, ids=["coding/t1"])
    assert len(tasks) == 1
    assert tasks[0].id == "coding/t1"


def test_load_real_tasks():
    """Smoke test: load all real task YAML files."""
    from capability.config import TASKS_DIR
    tasks = load_tasks(tasks_dir=TASKS_DIR, skip_invalid=True)
    assert len(tasks) >= 12  # We have 16 seed tasks
    categories = {t.category for t in tasks}
    assert "coding" in categories
    assert "agent" in categories
