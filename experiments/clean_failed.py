"""Remove rows saved while the model service was failing (e.g. DeepSeek 'Insufficient Balance').

Such rows have valid=False and no commands. Run this on the affected file, then rerun the same experiment
command: it fills in exactly the removed rows. A backup copy is kept as <file>.bak.

    python experiments\\clean_failed.py results\\e1_compliance_deepseek_def.csv
"""
import csv
import shutil
import sys

for path in sys.argv[1:]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0].keys()) if rows else []
    bad = [r for r in rows if r.get("valid", "").strip().lower() != "true" and r.get("commands", "") in ("", "None", "null")]
    keep = [r for r in rows if r not in bad]
    shutil.copy(path, path + ".bak")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(keep)
    by = {}
    for r in bad:
        by[r.get("config", "?")] = by.get(r.get("config", "?"), 0) + 1
    print(f"{path}: {len(rows)} rows, removed {len(bad)} failed rows {by}, kept {len(keep)} (backup: {path}.bak)")
