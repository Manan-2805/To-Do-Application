"""Enforce the bounded local release test budgets and report measured values."""

import csv
import json
import sys
from pathlib import Path


def check(name, minimum, failure_ratio, p95_limit):
    with (Path("lab-results") / f"{name}_stats.csv").open() as report:
        row = next(row for row in csv.DictReader(report) if row["Name"] == "Aggregated")
    requests = int(row["Request Count"])
    failures = int(row["Failure Count"])
    p95 = float(row["95%"])
    result = {"requests": requests, "failures": failures, "p95_ms": p95}
    print(f"{name}: {result}")
    ok = requests >= minimum and failures <= requests * failure_ratio and p95 <= p95_limit
    return result, ok


if __name__ == "__main__":
    load, load_ok = check("load", minimum=20, failure_ratio=0, p95_limit=750)
    stress, stress_ok = check("stress", minimum=500, failure_ratio=0.03, p95_limit=2000)
    summary = {
        "load": load,
        "stress": stress,
        "backend_ready_replica_peak": int(sys.argv[1]),
        "successful_cutover_samples": int(sys.argv[2]),
    }
    Path("lab-results/measurements.json").write_text(json.dumps(summary))
    if not (load_ok and stress_ok):
        sys.exit("Local release workload fell outside its documented budget.")
