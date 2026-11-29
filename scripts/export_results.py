"""Copy raw results to results/public without hostnames, local paths, kernel names or IDs.

Emulator logs are left out. Scan the copies before publishing them.
"""
import os
import re
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = [
    (re.compile(re.escape(str(ROOT))), "<project>"),
    (re.compile(re.escape(os.path.expanduser("~"))), "<home>"),
    (re.compile(re.escape(socket.gethostname())), "<host>"),
    (re.compile(r"Linux/\S+"), "Linux/<kernel>"),
    (re.compile(r"\b(AKIA|ASIA|AROA|AIDA)[A-Z0-9]{16}\b"), "<key-id>"),
    (re.compile(r"\b(?!0{12}\b)\d{12}\b"), "<account>"),
]
count = 0
for src in sorted((ROOT / "results/raw").rglob("*")):
    if src.suffix not in {".txt", ".jsonl", ".xml"}:
        continue
    text = src.read_text()
    for pattern, replacement in RULES:
        text = pattern.sub(replacement.replace("<", "[").replace(">", "]"), text)
    dst = ROOT / "results/public" / src.relative_to(ROOT / "results/raw")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text)
    count += 1
print(f"{count} files exported")
