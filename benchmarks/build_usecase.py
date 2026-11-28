"""Write UseCaseBench files and verify them.

For every problem: the reference must pass its own testbench, and every
mutant (a plausible bug) must FAIL it. A testbench that lets a mutant pass is
too weak, and the build stops.

    python benchmarks/build_usecase.py            # writes benchmarks/usecase/
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from tbgen import HEADER, interface_text, make_testbench  # noqa: E402
from usecase_problems import PROBLEMS  # noqa: E402
from rtlsmith.verilog import run_testbench  # noqa: E402


def as_top(code: str) -> str:
    return re.sub(r"\bRefModule\b", "TopModule", code)


def main(out_dir=HERE / "usecase"):
    out_dir.mkdir(parents=True, exist_ok=True)
    ok = True
    for i, pr in enumerate(PROBLEMS, 1):
        tid = f"UC{i:03d}_{pr['name']}"
        prompt = HEADER + interface_text(pr["spec"]) + "\n\n" + pr["story"] + "\n"
        tb = make_testbench(pr["spec"])
        ref = pr["ref"]
        res = run_testbench(as_top(ref), tb, ref)
        status = [f"ref:{'PASS' if res.passed else 'FAIL(' + res.reason + ')'}"]
        if not res.passed:
            ok = False
            print(res.log[-1500:])
        for j, (old, new) in enumerate(pr["mutants"]):
            if old not in ref:
                print(f"  {tid}: mutant {j} pattern not found: {old!r}")
                ok = False
                continue
            m = run_testbench(as_top(ref.replace(old, new, 1)), tb, ref)
            caught = not m.passed
            ok &= caught
            status.append(f"mut{j}:{'caught' if caught else 'MISSED'}")
        print(f"{tid:32s} {' '.join(status)}  ({res.samples} samples)")
        (out_dir / f"{tid}_prompt.txt").write_text(prompt)
        (out_dir / f"{tid}_ref.sv").write_text(ref)
        (out_dir / f"{tid}_test.sv").write_text(tb)
    print("ALL OK" if ok else "PROBLEMS FOUND")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
