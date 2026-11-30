"""
run.py — Single-Command Backend Launcher
==========================================
Starts both the FastAPI server and the Celery worker in parallel
from a single terminal. Handles graceful shutdown with Ctrl+C.

Usage:
    python run.py

Prerequisites:
    - Redis must already be running (default: localhost:6379)
    - .env file configured with at minimum GEMINI_API_KEY

This script spawns two child processes:
    1. uvicorn main:app       → FastAPI HTTP gateway (port 8000)
    2. celery -A celery_app   → Celery worker (solo pool for CPU-bound ML)

Press Ctrl+C to stop both processes cleanly.
"""

import sys
import signal
import subprocess
import time
import os

# ── Colors for terminal output ──────────────────────────────────────────
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"


def banner():
    print(f"""
{CYAN}{BOLD}═══════════════════════════════════════════════════════════════{RESET}
{CYAN}{BOLD}  🔬 Academic Semantic Plagiarism & Claim-Checking Engine{RESET}
{CYAN}{BOLD}═══════════════════════════════════════════════════════════════{RESET}
{GREEN}  Starting backend services...{RESET}
{YELLOW}  ├─ FastAPI server  →  http://localhost:8000{RESET}
{YELLOW}  ├─ Celery worker   →  solo pool (CPU-bound ML){RESET}
{YELLOW}  └─ Redis           →  assumed running on localhost:6379{RESET}
""")


def main():
    banner()

    # Working directory = this script's directory
    backend_dir = os.path.dirname(os.path.abspath(__file__))

    processes: list[subprocess.Popen] = []

    try:
        # ── 1. Start FastAPI via uvicorn ─────────────────────────────────
        print(f"{GREEN}[1/2]{RESET} Starting FastAPI server (uvicorn)...")
        api_proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn",
                "main:app",
                "--host", "0.0.0.0",
                "--port", "8000",
                "--reload",
            ],
            cwd=backend_dir,
            # Share stdout/stderr so logs appear in this terminal
        )
        processes.append(api_proc)
        time.sleep(1)  # Brief pause to let uvicorn bind the port

        # ── 2. Start Celery worker ───────────────────────────────────────
        print(f"{GREEN}[2/2]{RESET} Starting Celery worker (solo pool)...")
        celery_proc = subprocess.Popen(
            [
                sys.executable, "-m", "celery",
                "-A", "celery_app",
                "worker",
                "--loglevel=info",
                "--pool=solo",
            ],
            cwd=backend_dir,
        )
        processes.append(celery_proc)

        print(f"""
{GREEN}{BOLD}✅ All services running!{RESET}
{CYAN}   API:      http://localhost:8000{RESET}
{CYAN}   API Docs: http://localhost:8000/docs{RESET}
{CYAN}   Health:   http://localhost:8000/api/health{RESET}

{YELLOW}   Press Ctrl+C to stop all services.{RESET}
""")

        # ── Wait for either process to exit ──────────────────────────────
        while True:
            for proc in processes:
                retcode = proc.poll()
                if retcode is not None:
                    name = "FastAPI" if proc == api_proc else "Celery"
                    print(f"\n{RED}⚠️  {name} exited with code {retcode}{RESET}")
                    raise SystemExit(retcode)
            time.sleep(1)

    except KeyboardInterrupt:
        print(f"\n{YELLOW}🛑 Shutting down all services...{RESET}")

    finally:
        # ── Graceful shutdown ────────────────────────────────────────────
        for proc in processes:
            if proc.poll() is None:  # Still running
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

        print(f"{GREEN}✅ All services stopped cleanly.{RESET}")


if __name__ == "__main__":
    main()
