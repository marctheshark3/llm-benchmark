"""System information gathering for capability benchmark results."""

import platform
import subprocess
from datetime import datetime, timezone


def _run_cmd(cmd: list[str]) -> str:
    """Run a command and return stripped stdout, or empty string on failure."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        return result.stdout.strip()
    except Exception:
        return ""


def _get_gpu_info() -> str:
    """Detect GPU info via nvidia-smi."""
    output = _run_cmd(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    if output:
        lines = output.strip().split("\n")
        gpus = []
        for line in lines:
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2:
                gpus.append(f"{parts[0]} ({parts[1]} MB)")
            else:
                gpus.append(parts[0])
        return "; ".join(gpus)
    return "None detected"


def _get_ram_gb() -> float:
    """Get total RAM in GB."""
    try:
        import os
        mem_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        return round(mem_bytes / (1024**3), 1)
    except Exception:
        return 0.0


def _get_cpu_info() -> str:
    """Get CPU model name."""
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "Unknown"


def get_system_info(
    run_type: str = "capability",
    provider: str = "",
    model: str = "",
    tools_impl: str = "",
    judge_provider: str = "",
    judge_model: str = "",
    sandbox: str = "docker",
    task_count: int = 0,
    iterations: int = 1,
) -> dict:
    """Gather system info and run metadata."""
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hostname": platform.node(),
        "platform": f"{platform.system()} {platform.release()}",
        "python_version": platform.python_version(),
        "cpu": _get_cpu_info(),
        "cpu_count": platform.os.cpu_count(),
        "ram_gb": _get_ram_gb(),
        "gpu": _get_gpu_info(),
        "run_type": run_type,
        "schema_version": "capability-v1",
        "provider": provider,
        "model": model,
        "tools_impl": tools_impl,
        "judge_provider": judge_provider,
        "judge_model": judge_model,
        "sandbox": sandbox,
        "task_count": task_count,
        "iterations": iterations,
    }
