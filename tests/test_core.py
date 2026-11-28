import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rtlsmith.benchmark import evaluate, load_problems, pass_at_k  # noqa: E402
from rtlsmith.generate import GenConfig  # noqa: E402
from rtlsmith.prompts import build_messages, training_example  # noqa: E402
from rtlsmith.repair import generate_with_repair  # noqa: E402
from rtlsmith.verilog import compile_check, extract_code, have_iverilog  # noqa: E402

pytestmark = pytest.mark.skipif(not have_iverilog(), reason="iverilog not installed")
USECASE = ROOT / "benchmarks" / "usecase"
AND = "module TopModule(input a, input b, output y);\n  assign y = a & b;\nendmodule\n"


def test_extract_variants():
    assert extract_code(f"Sure!\n```verilog\n{AND}```\nHope it helps") == AND
    assert extract_code(f"[BEGIN]\n{AND}[DONE]") == AND
    assert extract_code(f"Here you go: {AND} done.").strip() == AND.strip()
    two = AND + "\nmodule B(); endmodule\n"
    assert extract_code(f"```verilog\n{two}```").count("endmodule") == 2


def test_compile_check():
    assert compile_check(AND).ok
    bad = compile_check("module TopModule(input a, output y); assign y = a &; endmodule")
    assert not bad.ok and bad.errors
    assert not compile_check("module T(input a, output y); Sub s(.a(a), .y(y)); endmodule").ok


def test_pass_at_k():
    assert pass_at_k(10, 0, 1) == 0
    assert pass_at_k(10, 10, 5) == 1
    assert abs(pass_at_k(10, 3, 1) - 0.3) < 1e-9


def test_usecase_refs_pass_and_wrong_fails():
    probs = load_problems(USECASE)
    assert len(probs) >= 15
    gens = [{"task_id": p.task_id, "completion": p.ref.replace("RefModule", "TopModule")}
            for p in probs]
    gens.append({"task_id": probs[0].task_id, "completion": AND})
    out = evaluate(probs, gens)
    assert all(r["passed"] for r in out["rows"][:-1])
    assert not out["rows"][-1]["passed"]


class FakeBackend:
    """First answer has a syntax error; once shown compiler feedback, it fixes it."""
    def __init__(self, good):
        self.good, self.calls = good, 0

    def generate(self, batch, cfg):
        self.calls += 1
        outs = []
        for msgs in batch:
            fixed = any("Compilation failed" in m["content"] for m in msgs if m["role"] == "user")
            code = self.good if fixed else self.good.replace("endmodule", "endmodul")
            outs.append([f"```verilog\n{code}```"] * cfg.n)
        return outs


def test_repair_loop_fixes_compile_errors():
    good = load_problems(USECASE)[0].ref.replace("RefModule", "TopModule")
    fb = FakeBackend(good)
    samples = generate_with_repair(fb, ["spec"], GenConfig(n=2), rounds=2)
    assert fb.calls == 2
    assert all(len(s["attempts"]) == 2 for s in samples[0])
    assert compile_check(extract_code(samples[0][0]["final"])).ok


def test_training_example_format():
    ex = training_example("Make an AND gate", AND)
    roles = [m["role"] for m in ex["messages"]]
    assert roles == ["system", "user", "assistant"]
    assert extract_code(ex["messages"][-1]["content"]) == AND
    assert len(build_messages("x", [("a", "err")])) == 4


def test_run_eval_score_only(tmp_path):
    probs = load_problems(USECASE)[:3]
    gens = tmp_path / "g.jsonl"
    with open(gens, "w") as f:
        for p in probs:
            ref = p.ref.replace("RefModule", "TopModule")
            f.write(json.dumps({"task_id": p.task_id, "first": AND, "final": ref,
                                "num_attempts": 2}) + "\n")
    r = subprocess.run([sys.executable, str(ROOT / "scripts/run_eval.py"), "--bench", str(USECASE),
                        "--limit", "3", "--score-only", str(gens), "--out", str(tmp_path),
                        "--tag", "t"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    s = json.loads((tmp_path / "t_usecase" / "summary.json").read_text())
    assert s["first_attempt"]["pass@1"] == 0
    assert s["after_repair"]["pass@1"] == 1
