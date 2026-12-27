#!/usr/bin/env python3
"""Production entrypoint for container platforms (Railway, Render, Fly, VMs).

Runs Alembic migrations against DATABASE_URL, then starts uvicorn listening on
the platform-provided PORT (default 8000). Exec replaces this process so
signals (SIGTERM) reach the server for graceful shutdown.

Usage:  python scripts/start_prod.py
Env:    DATABASE_URL (required for real deployments), PORT, WEB_WORKERS
"""
import os
import subprocess
import sys

WORKDIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_migrations() -> None:
    print("[start_prod] running database migrations: alembic upgrade head", flush=True)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=WORKDIR, check=True,
    )


def main() -> None:
    if not os.environ.get("DATABASE_URL"):
        print("[start_prod] DATABASE_URL is not set — refusing to start without a database.", flush=True)
        sys.exit(1)
    run_migrations()
    port = os.environ.get("PORT", "8000")
    workers = os.environ.get("WEB_WORKERS", "2")
    print(f"[start_prod] starting uvicorn on 0.0.0.0:{port} with {workers} worker(s)", flush=True)
    os.execvp(sys.executable, [
        sys.executable, "-m", "uvicorn", "app.main:app",
        "--host", "0.0.0.0", "--port", port, "--workers", workers,
    ])


if __name__ == "__main__":
    main()
