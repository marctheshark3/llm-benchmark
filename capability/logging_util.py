"""Rich console wrapper with fallback."""

import sys

try:
    from rich.console import Console
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
    from rich.table import Table
    from rich.panel import Panel
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

if RICH_AVAILABLE:
    console = Console()
else:
    class _FallbackConsole:
        def print(self, *args, **kwargs):
            kwargs.pop("style", None)
            kwargs.pop("highlight", None)
            print(*args, **kwargs)

        def rule(self, title=""):
            print(f"\n{'='*60}")
            if title:
                print(f"  {title}")
            print(f"{'='*60}")

    console = _FallbackConsole()


def log_info(msg: str):
    if RICH_AVAILABLE:
        console.print(f"[cyan]ℹ[/cyan] {msg}")
    else:
        print(f"[INFO] {msg}")


def log_warn(msg: str):
    if RICH_AVAILABLE:
        console.print(f"[yellow]⚠[/yellow] {msg}")
    else:
        print(f"[WARN] {msg}", file=sys.stderr)


def log_err(msg: str):
    if RICH_AVAILABLE:
        console.print(f"[red]✗[/red] {msg}")
    else:
        print(f"[ERROR] {msg}", file=sys.stderr)


def log_success(msg: str):
    if RICH_AVAILABLE:
        console.print(f"[green]✓[/green] {msg}")
    else:
        print(f"[OK] {msg}")


def progress_bar(description="Running..."):
    """Return a rich Progress context manager or a no-op fallback."""
    if RICH_AVAILABLE:
        return Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
        )
    else:
        class _NoOpProgress:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def add_task(self, desc, total=None): return 0
            def update(self, task_id, advance=1): pass
        return _NoOpProgress()
