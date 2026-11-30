"""Fail on recognizable credential values while allowing documented variable names."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
patterns = [
    r"\bhf_[A-Za-z0-9]{25,}\b",
    r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b",
    r"\bsk-(?:proj-)?[A-Za-z0-9_-]{30,}\b",
    r"\bpat-(?:na|eu)\d-[A-Za-z0-9-]{30,}\b",
]
files = [
    p
    for p in ROOT.rglob("*")
    if p.is_file()
    and not any(
        part
        in {
            "node_modules",
            "runtime",
            "target",
            "logs",
            "__pycache__",
            ".git",
            ".mypy_cache",
            ".ruff_cache",
            ".pytest_cache",
        }
        for part in p.relative_to(ROOT).parts
    )
    and p.suffix not in {".gif", ".png", ".jpg", ".pyc"}
]
bad = []
for path in files:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if any(re.search(pattern, text) for pattern in patterns):
        bad.append(path.relative_to(ROOT).as_posix())
assert not bad, f"Possible credential values found in: {bad}"
print(f"Credential-pattern scan passed for {len(files)} source/data/doc files; no values printed.")
