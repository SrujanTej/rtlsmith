"""How many failures are caused only by using the wrong reset style?

Many specs ask for a *synchronous* reset (reset acts only on the clock edge),
but models often write an *asynchronous* one:
    always @(posedge clk or posedge reset)     # asynchronous
    always @(posedge clk)                      # synchronous
For every generated design whose problem asks for a synchronous reset and
which uses an asynchronous one, this script changes ONLY the sensitivity list
to `always @(posedge clk)` and re-runs the testbench. A design that passes
after this change failed only because of the reset style; one that still fails
has other bugs as well (logic or compile errors).

  python scripts/reset_analysis.py results/base3b_usecase benchmarks/usecase
  python scripts/reset_analysis.py results/base3b_dataset_spec-to-rtl third_party/verilog-eval/dataset_spec-to-rtl
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rtlsmith.benchmark import load_problems  # noqa: E402
from rtlsmith.verilog import extract_code, run_testbench  # noqa: E402

ASYNC = re.compile(
    r"always\s*@\s*\(\s*(?:posedge\s+clk\s+or\s+(?:pos|neg)edge\s+reset"
    r"|(?:pos|neg)edge\s+reset\s+or\s+posedge\s+clk)\s*\)")


def wants_sync_reset(prompt):
    p = prompt.lower()
    return "synchronous" in p and "asynchronous" not in p


def make_sync(code):
    return ASYNC.sub("always @(posedge clk)", code)


def main(run_dir, bench_dir, key="first"):
    problems = {p.task_id: p for p in load_problems(bench_dir)}
    gens = [json.loads(l) for l in open(Path(run_dir) / "generations.jsonl") if l.strip()]
    rows, counts = [], dict(sync_spec=0, async_used=0, failed=0, fixed=0, still_failing=0)
    for g in gens:
        p = problems[g["task_id"]]
        if not wants_sync_reset(p.prompt):
            continue
        counts["sync_spec"] += 1
        code = extract_code(g[key])
        if not ASYNC.search(code):
            continue
        counts["async_used"] += 1
        before = run_testbench(code, p.test, p.ref)
        if before.passed:
            continue
        counts["failed"] += 1
        after = run_testbench(make_sync(code), p.test, p.ref)
        counts["fixed" if after.passed else "still_failing"] += 1
        rows.append({"task_id": g["task_id"], "before": before.reason,
                     "after_sync_fix": after.reason, "passes_after_fix": after.passed})

    n = len(gens)
    print(f"{Path(run_dir).name} ({key} attempt), {n} problems")
    print(f"  problems asking for a synchronous reset:         {counts['sync_spec']}")
    print(f"  ...where the model used an asynchronous reset:   {counts['async_used']}")
    print(f"  ...and the design failed:                        {counts['failed']}")
    print(f"  passes after changing ONLY the reset style:      {counts['fixed']}  "
          f"(+{100 * counts['fixed'] / n:.1f} points of pass@1)")
    print(f"  still fails (other bugs as well):               {counts['still_failing']}")
    out = Path(run_dir) / "reset_analysis.json"
    out.write_text(json.dumps({"counts": counts, "rows": rows}, indent=2))
    print(f"  details: {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
