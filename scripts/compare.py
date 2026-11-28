"""Print a Markdown results table from results/*/summary.json (paste into README).

  python scripts/compare.py results
"""
import json
import sys
from pathlib import Path


def main(root="results"):
    rows = []
    for f in sorted(Path(root).glob("*/summary.json")):
        s = json.loads(f.read_text())
        tag, bench = f.parent.name.split("_", 1)
        fa, ar = s["first_attempt"], s.get("after_repair")
        rows.append((bench, tag, fa.get("pass@1", 0), fa["compile_rate"],
                     ar.get("pass@1") if ar else None, ar["compile_rate"] if ar else None))
    print("| Benchmark | Model | pass@1 | compile rate | pass@1 + repair | compile + repair |")
    print("|---|---|---|---|---|---|")
    pct = lambda x: "–" if x is None else f"{100 * x:.1f}%"
    for b, t, p, c, rp, rc in sorted(rows):
        print(f"| {b} | {t} | {pct(p)} | {pct(c)} | {pct(rp)} | {pct(rc)} |")


if __name__ == "__main__":
    main(*sys.argv[1:])
