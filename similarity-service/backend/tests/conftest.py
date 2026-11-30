"""Shared test setup: make the backend modules importable as top-level modules (as run.py does)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
