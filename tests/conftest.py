# tests/conftest.py
# Puts tests/ on sys.path on purpose, so `from fakes import ...` doesn't depend on pytest's import mode.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
