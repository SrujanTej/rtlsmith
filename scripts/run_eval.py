"""Generate solutions for a benchmark and score them.

  # base model, greedy, VerilogEval v2 spec-to-rtl
  python scripts/run_eval.py --bench third_party/verilog-eval/dataset_spec-to-rtl \
      --backend hf --model Qwen/Qwen2.5-Coder-7B-Instruct --tag base

  # fine-tuned adapter + 2 rounds of compile-feedback repair, on UseCaseBench
  python scripts/run_eval.py --bench benchmarks/usecase --backend hf \
      --model Qwen/Qwen2.5-Coder-7B-Instruct --adapter YOU/rtlsmith-7b-lora \
      --repair-rounds 2 --tag ft

  # re-score existing generations (no GPU needed)
  python scripts/run_eval.py --bench benchmarks/usecase --score-only results/ft_usecase/generations.jsonl

Outputs results/<tag>_<bench>/{generations.jsonl, summary.json}. With repair,
summary.json reports both the first-attempt and the post-repair score.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rtlsmith.benchmark import evaluate, load_problems, read_jsonl, write_jsonl  # noqa: E402
from rtlsmith.generate import GenConfig, load_backend  # noqa: E402
from rtlsmith.repair import generate_with_repair  # noqa: E402


def summarize(problems, gens, key):
    rows = [{"task_id": g["task_id"], "completion": g[key]} for g in gens]
    return evaluate(problems, rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--backend", default="hf", choices=["hf", "openai"])
    ap.add_argument("--model")
    ap.add_argument("--adapter")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--max-new-tokens", type=int, default=1536)
    ap.add_argument("--repair-rounds", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="first N problems only (smoke test)")
    ap.add_argument("--tag", default="run")
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--score-only", metavar="GENERATIONS_JSONL")
    a = ap.parse_args()

    problems = load_problems(a.bench)
    if a.limit:
        problems = problems[: a.limit]
    bench_name = Path(a.bench.rstrip("/")).name
    out = Path(a.out) / f"{a.tag}_{bench_name}"
    out.mkdir(parents=True, exist_ok=True)

    if a.score_only:
        gens = read_jsonl(a.score_only)
        ids = {p.task_id for p in problems}
        gens = [g for g in gens if g["task_id"] in ids]
    else:
        backend = load_backend(a.backend, a.model, a.adapter)
        cfg = GenConfig(a.n, a.temperature, a.top_p, a.max_new_tokens)
        t = time.time()
        samples = generate_with_repair(backend, [p.prompt for p in problems], cfg,
                                       rounds=a.repair_rounds)
        gens = [{"task_id": p.task_id, "sample": j, "first": s["attempts"][0],
                 "final": s["final"], "num_attempts": len(s["attempts"])}
                for p, ss in zip(problems, samples) for j, s in enumerate(ss)]
        print(f"generation took {time.time() - t:.0f}s")
        write_jsonl(out / "generations.jsonl", gens)

    first = summarize(problems, gens, "first")
    summary = {"config": vars(a), "first_attempt": first["summary"]}
    if any(g.get("num_attempts", 1) > 1 for g in gens):
        summary["after_repair"] = summarize(problems, gens, "final")["summary"]
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    write_jsonl(out / "scored.jsonl", first["rows"])
    for k in ("first_attempt", "after_repair"):
        if k in summary:
            s = summary[k]
            print(f"{k:14s} pass@1={s.get('pass@1', 0):.3f}  compile={s['compile_rate']:.3f}  "
                  f"{s['outcomes']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
