# tools/mutation_check.py
# Proves the tests catch real bugs. Each mutant below is a bug we could actually write by accident. We plant
# it in a throwaway copy of src/, run the suite, and the suite HAS to fail. If a mutant survives, the tests
# have a hole, and this script exits non-zero so CI goes red.
# run from repo root: python tools/mutation_check.py
# author: https://github.com/macmaia

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = "src/tarja_comprehend"

# (name, file, original text, buggy text). The original must show up exactly once, or the mutant is stale.
MUTANTS = [
    ("tie goes to Comprehend", "_detect.py", "(-_length(p[0]), p[1],", "(-_length(p[0]), -p[1],"),
    ("shorter span wins", "_detect.py", "(-_length(p[0]), p[1],", "(_length(p[0]), p[1],"),
    (
        "pt sent to Comprehend",
        "_detect.py",
        'COMPREHEND_PII_LANGUAGES = ("en", "es")',
        'COMPREHEND_PII_LANGUAGES = ("en", "es", "pt")',
    ),
    ("missing Score accepted", "_detect.py", 'and isinstance(e.get("Score"), (int, float))', "and True"),
    ("offsets not range-checked", "_detect.py", 'and 0 <= e["BeginOffset"] < e["EndOffset"] <= text_length', "and True"),
    ("suspects skipped in redact", "_redact.py", "report_invalid=True)", "report_invalid=False)"),
    (
        "no union before redaction",
        "_redact.py",
        "union_spans(ours + theirs)",
        "sorted(ours + theirs, key=lambda e: e['BeginOffset'])",
    ),
    ("MASK shortens text", "_redact.py", "mask_character * (end - b)", "mask_character"),
    ("overlap not refused", "_redact.py", 'raise ValueError("overlapping entities")', "pass"),
    ("getattr recursion back", "_client.py", 'inner = self.__dict__.get("_inner")', "inner = self._inner"),
    ("score forced to 1", "_detect.py", '"Score": float(match.score),', '"Score": 1.0,'),
]


def run_suite(src: Path) -> int:
    env = dict(os.environ, PYTHONPATH=str(src))
    # -x stops at the first failure, which is all we need to know the mutant was caught
    cmd = [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", str(ROOT / "tests")]
    return subprocess.run(cmd, env=env, cwd=ROOT, capture_output=True).returncode


def main() -> int:
    survivors = []
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        # sanity check first: the clean copy must pass, or every "caught" mutant would be meaningless
        shutil.copytree(ROOT / "src", src)
        if run_suite(src) != 0:
            print("clean copy fails the suite, fix that first")
            return 2
        for name, fname, old, new in MUTANTS:
            target = src / "tarja_comprehend" / fname
            original = target.read_text()
            if original.count(old) != 1:
                print(f"STALE   {name}: pattern not found exactly once")
                survivors.append(name)
                continue
            target.write_text(original.replace(old, new))
            caught = run_suite(src) != 0
            target.write_text(original)
            print(f"{'caught ' if caught else 'SURVIVED'} {name}")
            if not caught:
                survivors.append(name)
    print(f"\n{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants caught")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
