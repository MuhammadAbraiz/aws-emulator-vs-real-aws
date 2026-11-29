"""Summarise runs: python -m scripts.compare results/raw/RUN [results/raw/RUN ...]"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

runs = [Path(a) for a in sys.argv[1:]]
table = {}
for run in runs:
    for case in ET.parse(run / "junit.xml").getroot().iter("testcase"):
        bad = case.find("failure") is not None or case.find("error") is not None
        table.setdefault(case.get("name"), {})[run.name] = "FAIL" if bad else "pass"
print(f"{'test':<56}" + "".join(f"{r.name:<18}" for r in runs))
for test, got in table.items():
    print(f"{test:<56}" + "".join(f"{got.get(r.name, 'not run'):<18}" for r in runs))
for r in runs:
    vals = [v[r.name] for v in table.values() if r.name in v]
    print(f"{r.name}: {vals.count('pass')} passed, {vals.count('FAIL')} failed")
