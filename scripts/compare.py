"""Summarise runs: python -m scripts.compare results/raw/RUN [results/raw/RUN ...]"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

runs = [Path(a) for a in sys.argv[1:]]
table = {}
for run in runs:
    for case in ET.parse(run / "junit.xml").getroot().iter("testcase"):
        bad = case.find("failure") is not None or case.find("error") is not None
        skipped = case.find("skipped")
        if skipped is not None:
            result = "xfail" if skipped.get("type") == "pytest.xfail" else "skip"
        else:
            result = "FAIL" if bad else "pass"
        table.setdefault(case.get("name"), {})[run.name] = result
print(f"{'test':<56}" + "".join(f"{r.name:<18}" for r in runs))
for test, got in table.items():
    print(f"{test:<56}" + "".join(f"{got.get(r.name, 'not run'):<18}" for r in runs))
for r in runs:
    vals = [v[r.name] for v in table.values() if r.name in v]
    extra = "".join(f", {vals.count(k)} {k}" for k in ("xfail", "skip") if vals.count(k))
    print(f"{r.name}: {vals.count('pass')} passed, {vals.count('FAIL')} failed{extra}")
