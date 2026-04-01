#!/usr/bin/env python3
"""
Simple HTTP server for the LLM Benchmark dashboard.
Serves static files + a JSON API for benchmark results.
"""

import http.server
import json
import os
import sys
from pathlib import Path

PORT = int(os.environ.get("PORT", 9090))
BASE_DIR = Path(__file__).parent
DASHBOARD_DIR = BASE_DIR / "dashboard"
RESULTS_DIR = BASE_DIR / "results"


class BenchmarkHandler(http.server.SimpleHTTPRequestHandler):
    """Custom handler that serves dashboard files and results API."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DASHBOARD_DIR), **kwargs)

    def do_GET(self):
        # API: list result files
        if self.path == "/api/results":
            self._send_json(self._list_results())
            return

        # API: get specific result file
        if self.path.startswith("/api/results/"):
            filename = self.path[len("/api/results/"):]
            self._serve_result_file(filename)
            return

        # Serve static files from dashboard/
        super().do_GET()

    def _list_results(self):
        """List all JSON result files, sorted newest first."""
        if not RESULTS_DIR.exists():
            return []
        files = sorted(
            [f.name for f in RESULTS_DIR.glob("*.json")],
            reverse=True
        )
        return files

    def _serve_result_file(self, filename):
        """Serve a specific result JSON file."""
        # Sanitize filename to prevent directory traversal
        safe_name = Path(filename).name
        filepath = RESULTS_DIR / safe_name

        if not filepath.exists() or not filepath.suffix == ".json":
            self.send_error(404, "Result file not found")
            return

        try:
            data = json.loads(filepath.read_text())
            self._send_json(data)
        except (json.JSONDecodeError, OSError) as e:
            self.send_error(500, f"Error reading file: {e}")

    def _send_json(self, data):
        """Send a JSON response."""
        body = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        """Quieter logging — only show non-200 or API requests."""
        try:
            formatted = format % args
            if "/api/" in formatted or "200" not in formatted:
                super().log_message(format, *args)
        except Exception:
            super().log_message(format, *args)


def main():
    server = http.server.HTTPServer(("0.0.0.0", PORT), BenchmarkHandler)
    print(f"\n  LLM Benchmark Dashboard")
    print(f"  ───────────────────────")
    print(f"  Running at: http://localhost:{PORT}")
    print(f"  Serving:    {DASHBOARD_DIR}")
    print(f"  Results:    {RESULTS_DIR}")
    print(f"\n  Press Ctrl+C to stop\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Shutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
