"""Docker-backed code execution sandbox for untrusted model outputs."""

import os
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from capability.config import DOCKER_IMAGE, DOCKER_MEMORY_LIMIT, DOCKER_CPUS


@dataclass
class SandboxResult:
    """Result of a sandboxed code execution."""
    stdout: str = ""
    stderr: str = ""
    returncode: int = -1
    duration_s: float = 0.0
    timed_out: bool = False
    oom: bool = False


def ensure_docker_available() -> None:
    """Check that Docker CLI is installed and the daemon is running."""
    try:
        result = subprocess.run(
            ["docker", "version"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Docker daemon not responding.\n"
                f"stderr: {result.stderr.strip()}\n"
                f"Ensure Docker is installed and the daemon is running."
            )
    except FileNotFoundError:
        raise RuntimeError(
            "Docker CLI not found. Install Docker to run capability benchmarks.\n"
            "See: https://docs.docker.com/get-docker/"
        )


def _ensure_image(image: str = DOCKER_IMAGE) -> None:
    """Pull the Docker image if not already available."""
    result = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True, timeout=10,
    )
    if result.returncode != 0:
        from capability.logging_util import log_info
        log_info(f"Pulling Docker image {image}...")
        subprocess.run(
            ["docker", "pull", image],
            timeout=300,
            check=True,
        )


def run_python(
    code: str,
    stdin: str = "",
    timeout_s: float = 10.0,
    mem_limit: str = DOCKER_MEMORY_LIMIT,
    cpus: str = DOCKER_CPUS,
    workdir: Path | None = None,
    extra_files: dict[str, str] | None = None,
) -> SandboxResult:
    """Execute Python code in a Docker container.

    Args:
        code: Python source code to execute.
        stdin: Input to pass via stdin.
        timeout_s: Maximum execution time in seconds.
        mem_limit: Docker memory limit (e.g. "512m").
        cpus: Docker CPU limit (e.g. "1").
        workdir: Optional host directory to mount as /w.
        extra_files: Additional files to write {filename: content}.
    """
    ensure_docker_available()
    _ensure_image()

    tmpdir = tempfile.mkdtemp(prefix="cap_sbx_")
    container_name = f"cap_sbx_{uuid.uuid4().hex[:12]}"

    try:
        # Write the code file
        solution_path = os.path.join(tmpdir, "solution.py")
        with open(solution_path, "w") as f:
            f.write(code)

        # Write any extra files
        if extra_files:
            for name, content in extra_files.items():
                fpath = os.path.join(tmpdir, name)
                os.makedirs(os.path.dirname(fpath), exist_ok=True)
                with open(fpath, "w") as f:
                    f.write(content)

        # Copy workdir contents if provided
        if workdir and workdir.exists():
            import shutil
            for item in workdir.iterdir():
                dest = os.path.join(tmpdir, item.name)
                if item.is_dir():
                    shutil.copytree(item, dest, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest)

        cmd = [
            "docker", "run",
            "--rm",
            "--name", container_name,
            "--network", "none",
            "--memory", mem_limit,
            "--cpus", cpus,
            "--read-only",
            "--tmpfs", "/tmp:exec,size=64m",
            "-v", f"{tmpdir}:/w:ro",
            "-w", "/w",
            DOCKER_IMAGE,
            "python", "-I", "-S", "solution.py",
        ]

        import time
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                input=stdin,
                capture_output=True,
                text=True,
                timeout=timeout_s + 5,  # small grace period for Docker overhead
            )
            duration = time.perf_counter() - start
            return SandboxResult(
                stdout=proc.stdout,
                stderr=proc.stderr,
                returncode=proc.returncode,
                duration_s=duration,
                timed_out=False,
                oom=proc.returncode == 137,  # OOM kill signal
            )
        except subprocess.TimeoutExpired:
            duration = time.perf_counter() - start
            # Kill the container
            subprocess.run(
                ["docker", "kill", container_name],
                capture_output=True, timeout=10,
            )
            return SandboxResult(
                stdout="",
                stderr="Execution timed out",
                returncode=-1,
                duration_s=duration,
                timed_out=True,
            )
    finally:
        # Cleanup temp directory
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


def run_pytest(
    solution_code: str,
    tests_code: str,
    timeout_s: float = 30.0,
    mem_limit: str = DOCKER_MEMORY_LIMIT,
) -> SandboxResult:
    """Run pytest against solution code in a Docker container.

    Args:
        solution_code: The solution module code.
        tests_code: The test file code (imports from solution).
        timeout_s: Maximum execution time.
        mem_limit: Docker memory limit.
    """
    ensure_docker_available()
    _ensure_image()

    tmpdir = tempfile.mkdtemp(prefix="cap_test_")
    container_name = f"cap_test_{uuid.uuid4().hex[:12]}"

    try:
        with open(os.path.join(tmpdir, "solution.py"), "w") as f:
            f.write(solution_code)
        with open(os.path.join(tmpdir, "test_solution.py"), "w") as f:
            f.write(tests_code)

        cmd = [
            "docker", "run",
            "--rm",
            "--name", container_name,
            "--network", "none",
            "--memory", mem_limit,
            "--cpus", DOCKER_CPUS,
            "--tmpfs", "/tmp:exec,size=64m",
            "-v", f"{tmpdir}:/w",
            "-w", "/w",
            DOCKER_IMAGE,
            "python", "-m", "pytest", "-q", "--tb=short", "test_solution.py",
        ]

        import time
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_s + 5,
            )
            duration = time.perf_counter() - start
            return SandboxResult(
                stdout=proc.stdout,
                stderr=proc.stderr,
                returncode=proc.returncode,
                duration_s=duration,
                timed_out=False,
                oom=proc.returncode == 137,
            )
        except subprocess.TimeoutExpired:
            duration = time.perf_counter() - start
            subprocess.run(
                ["docker", "kill", container_name],
                capture_output=True, timeout=10,
            )
            return SandboxResult(
                stdout="",
                stderr="Test execution timed out",
                returncode=-1,
                duration_s=duration,
                timed_out=True,
            )
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


def run_shell_command(
    command: str,
    workdir: Path | None = None,
    timeout_s: float = 30.0,
    mem_limit: str = DOCKER_MEMORY_LIMIT,
) -> SandboxResult:
    """Run a shell command in a Docker container.

    Args:
        command: Shell command to execute.
        workdir: Host directory to mount read-write as /w.
        timeout_s: Maximum execution time.
        mem_limit: Docker memory limit.
    """
    ensure_docker_available()
    _ensure_image()

    container_name = f"cap_shell_{uuid.uuid4().hex[:12]}"
    mount_dir = str(workdir) if workdir else "/tmp"

    cmd = [
        "docker", "run",
        "--rm",
        "--name", container_name,
        "--network", "none",
        "--memory", mem_limit,
        "--cpus", DOCKER_CPUS,
        "--tmpfs", "/tmp:exec,size=64m",
        "-v", f"{mount_dir}:/w",
        "-w", "/w",
        DOCKER_IMAGE,
        "sh", "-c", command,
    ]

    import time
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s + 5,
        )
        duration = time.perf_counter() - start
        return SandboxResult(
            stdout=proc.stdout,
            stderr=proc.stderr,
            returncode=proc.returncode,
            duration_s=duration,
            timed_out=False,
            oom=proc.returncode == 137,
        )
    except subprocess.TimeoutExpired:
        duration = time.perf_counter() - start
        subprocess.run(
            ["docker", "kill", container_name],
            capture_output=True, timeout=10,
        )
        return SandboxResult(
            stdout="",
            stderr="Command timed out",
            returncode=-1,
            duration_s=duration,
            timed_out=True,
        )
