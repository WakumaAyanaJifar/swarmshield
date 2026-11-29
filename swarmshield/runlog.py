"""Result logging: append-only CSV per experiment + a JSON file with the run settings.

Rows are flushed immediately, so a crashed or interrupted run keeps everything done so far,
and `done_keys()` lets an experiment resume where it stopped.
"""

import csv
import datetime
import json
import os
import platform

from . import attacks, config


class CsvLog:
    def __init__(self, name, fields):
        config.ensure_dirs()
        self.path = os.path.join(config.RESULTS_DIR, f"{name}.csv")
        self.fields = fields
        new = not os.path.exists(self.path)
        self._f = open(self.path, "a", newline="", encoding="utf-8")
        self._w = csv.DictWriter(self._f, fieldnames=fields, extrasaction="ignore")
        if new:
            self._w.writeheader()
            self._f.flush()

    def write(self, row):
        self._w.writerow({k: _cell(row.get(k)) for k in self.fields})
        self._f.flush()

    def close(self):
        self._f.close()


def _cell(v):
    if isinstance(v, (list, dict, tuple)):
        return json.dumps(v)
    return v


def done_keys(name, key_fields):
    """Set of tuples already present in results/<name>.csv (for resuming)."""
    path = os.path.join(config.RESULTS_DIR, f"{name}.csv")
    if not os.path.exists(path):
        return set()
    with open(path, newline="", encoding="utf-8") as f:
        return {tuple(row[k] for k in key_fields) for row in csv.DictReader(f)}


def read_rows(name):
    path = os.path.join(config.RESULTS_DIR, f"{name}.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_settings(name, settings):
    config.ensure_dirs()
    meta = {"experiment": name, "started": datetime.datetime.now().isoformat(timespec="seconds"),
            "python": platform.python_version(), "machine": platform.node(),
            "sign_library_hash": attacks.library_hash(), **settings}
    path = os.path.join(config.RESULTS_DIR, f"{name}_settings.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, default=str)
    return path


def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes")
