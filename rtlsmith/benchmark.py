"""Load benchmark problems and score generated solutions.

Problem directories use VerilogEval v2's layout, so the same code scores
VerilogEval spec-to-rtl and our own UseCaseBench:

    <name>_prompt.txt   natural-language spec (module must be named TopModule)
    <name>_ref.sv       reference solution (module RefModule)
    <name>_test.sv      self-checking testbench (module tb)
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from .verilog import FAIL_CODES, extract_code, run_testbench


@dataclass
class Problem:
    task_id: str
    prompt: str
    ref: str
    test: str


def load_problems(directory: str | Path) -> list[Problem]:
    d = Path(directory)
    probs = []
    for p in sorted(d.glob("*_prompt.txt")):
        tid = p.name[: -len("_prompt.txt")]
        probs.append(Problem(tid, p.read_text(), Path(d, f"{tid}_ref.sv").read_text(),
                             Path(d, f"{tid}_test.sv").read_text()))
    if not probs:
        raise FileNotFoundError(f"no *_prompt.txt problems found in {d}")
    return probs


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator (Chen et al., 2021)."""
    if n - c < k:
        return 1.0
    return 1.0 - math.prod(1.0 - k / i for i in range(n - c + 1, n + 1))


def score_one(problem: Problem, completion: str) -> dict:
    code = extract_code(completion)
    res = run_testbench(code, problem.test, problem.ref)
    return {"passed": res.passed, "code": res.code, "reason": res.reason,
            "mismatches": res.mismatches, "samples": res.samples}


def evaluate(problems: list[Problem], generations: list[dict], workers: int = 8,
             ks: tuple[int, ...] = (1, 5, 10)) -> dict:
    """Score generations: list of {"task_id", "completion"} (several per task allowed)."""
    by_id = {p.task_id: p for p in problems}
    unknown = {g["task_id"] for g in generations} - by_id.keys()
    if unknown:
        raise KeyError(f"generations reference unknown tasks: {sorted(unknown)[:5]}")

    def work(g):
        return {**g, **score_one(by_id[g["task_id"]], g["completion"])}

    with ThreadPoolExecutor(workers) as ex:
        rows = list(ex.map(work, generations))

    per_task = defaultdict(list)
    for r in rows:
        per_task[r["task_id"]].append(r["passed"])
    missing = [p.task_id for p in problems if p.task_id not in per_task]
    summary = {"num_problems": len(problems), "num_scored": len(per_task),
               "missing_tasks": missing}
    n_min = min((len(v) for v in per_task.values()), default=0)
    for k in ks:
        if k <= n_min:
            # Missing tasks count as 0 so partial runs can't inflate the score.
            tot = sum(pass_at_k(len(v), sum(v), k) for v in per_task.values())
            summary[f"pass@{k}"] = tot / len(problems)
    codes = Counter(r["code"] for r in rows)
    summary["outcomes"] = {FAIL_CODES[c]: n for c, n in codes.most_common()}
    summary["compile_rate"] = sum(n for c, n in codes.items()
                                  if c in (".", "T", "r", "R")) / max(len(rows), 1)
    summary["per_task"] = {t: sum(v) / len(v) for t, v in sorted(per_task.items())}
    return {"summary": summary, "rows": rows}


def read_jsonl(path) -> list[dict]:
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(path, rows) -> None:
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
