"""Break down why generated designs fail (for the README and the research plan).

  python scripts/failure_report.py results            # every run under results/
  python scripts/failure_report.py results/base3b_usecase

For each run folder (with scored.jsonl) writes failures.csv (one row per
problem) and prints a table of outcomes grouped into four buckets:
pass / syntax error / other compile error / functional (wrong output, timeout,
reset). Also writes results/failure_summary.csv covering all runs.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rtlsmith.verilog import FAIL_CODES  # noqa: E402

BUCKET = {".": "pass", "S": "syntax error", "T": "functional", "r": "functional",
          "R": "functional"}  # everything else = other compile error
BUCKETS = ["pass", "syntax error", "other compile error", "functional"]


def bucket(code):
    return BUCKET.get(code, "other compile error")


def report(run_dir: Path):
    rows = [json.loads(l) for l in open(run_dir / "scored.jsonl") if l.strip()]
    with open(run_dir / "failures.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "sample", "bucket", "code", "detail", "reason"])
        for r in rows:
            w.writerow([r["task_id"], r.get("sample", 0), bucket(r["code"]), r["code"],
                        FAIL_CODES.get(r["code"], "?"), (r.get("reason") or "")[:200]])
    counts = Counter(bucket(r["code"]) for r in rows)
    detail = Counter(FAIL_CODES.get(r["code"], "?") for r in rows if r["code"] != ".")
    return len(rows), counts, detail


def main(target="results"):
    t = Path(target)
    runs = [t] if (t / "scored.jsonl").exists() else sorted(p.parent for p in t.glob("*/scored.jsonl"))
    if not runs:
        sys.exit(f"no scored.jsonl under {t}")
    summary = []
    print("| Run | n | " + " | ".join(BUCKETS) + " |")
    print("|---|---|" + "---|" * len(BUCKETS))
    for run in runs:
        n, counts, detail = report(run)
        cells = [f"{counts[b]} ({100 * counts[b] / n:.0f}%)" for b in BUCKETS]
        print(f"| {run.name} | {n} | " + " | ".join(cells) + " |")
        summary.append([run.name, n] + [counts[b] for b in BUCKETS])
        top = ", ".join(f"{k}: {v}" for k, v in detail.most_common(4))
        print(f"|   top failure types: {top} |" + " |" * (len(BUCKETS) + 1))
    out = (t if not (t / "scored.jsonl").exists() else t.parent) / "failure_summary.csv"
    with open(out, "w", newline="") as f:
        csv.writer(f).writerows([["run", "n"] + BUCKETS] + summary)
    print(f"\nwrote failures.csv in each run folder and {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
