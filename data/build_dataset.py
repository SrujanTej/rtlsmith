"""Build the training dataset: (specification, Verilog code) pairs that compile.

Steps
  1. load      three public datasets (RTLCoder, OriGen, OpenRTLSet)
  2. clean     pull the code out, drop samples that are too short/long
  3. dedup     remove exact and near-duplicate code (MinHash)
  4. compile   keep only code that compiles on its own with iverilog
  5. decontam  remove samples that copy text from the benchmarks we test on
  6. save      stop when each source reaches its cap, split train/val, write JSONL
               (steps 4-6 run together in batches, in random order)

Usage (on Kaggle, see notebooks/1_build_dataset.ipynb):
  python data/build_dataset.py --bench third_party/verilog-eval/dataset_spec-to-rtl benchmarks/usecase
"""
import argparse
import gc
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rtlsmith.prompts import training_example  # noqa: E402
from rtlsmith.verilog import compile_check, extract_code, strip_comments  # noqa: E402

MAX_CODE_CHARS = 6000      # longer samples don't fit in T4 memory during training
MIN_SPEC_CHARS = 25
MAX_SPEC_CHARS = 4000
BATCH = 4000              # samples compile-checked per round


# ----------------------------------------------------------------------------
# 1. Load. Every loader returns dicts {"spec", "code", "source"}.
# ----------------------------------------------------------------------------

def load_rtlcoder(cache):
    """RTLCoder Resyn27k: ~27k GPT-generated (instruction, code) pairs, on GitHub."""
    folder = cache / "RTL-Coder"
    if not folder.exists():
        subprocess.run(["git", "clone", "--depth", "1",
                        "https://github.com/hkust-zhiyao/RTL-Coder", str(folder)], check=True)
    for line in open(folder / "dataset" / "Resyn27k.json"):
        row = json.loads(line)
        yield {"spec": row["Instruction"], "code": row["Response"][0], "source": "rtlcoder"}


def load_origen(cache):
    """OriGen: ~222k (instruction, code) pairs on Hugging Face."""
    from datasets import load_dataset
    for row in load_dataset("henryen/origen_dataset_instruction", split="train"):
        yield {"spec": row["Instruction"], "code": row["Response"], "source": "origen"}


def load_openrtlset(cache):
    """OpenRTLSet: ~131k real GitHub modules with LLM-written descriptions."""
    from datasets import load_dataset
    rng = random.Random(0)
    for row in load_dataset("ESCAD/OpenRTLSet", split="train"):
        desc = re.sub(r"<think>.*?</think>", "", row["llm_response"] or "", flags=re.S).strip()
        if not desc or not row["full_code"]:
            continue
        # Half of the specs include the port list (like VerilogEval), half describe
        # only the behaviour (like a real use-case request).
        if row["ioheader"] and rng.random() < 0.5:
            spec = f"Implement this Verilog module.\n\n{desc}\n\nModule interface:\n{row['ioheader']}"
        else:
            spec = f"Write a Verilog module that does the following.\n\n{desc}"
        yield {"spec": spec, "code": row["full_code"], "source": "openrtlset"}


LOADERS = {"rtlcoder": load_rtlcoder, "origen": load_origen, "openrtlset": load_openrtlset}


# ----------------------------------------------------------------------------
# 2. Clean
# ----------------------------------------------------------------------------

def clean(sample):
    spec = (sample["spec"] or "").strip()
    code = extract_code(sample["code"] or "")
    if not (MIN_SPEC_CHARS <= len(spec) <= MAX_SPEC_CHARS):
        return None
    if "endmodule" not in code or len(code) > MAX_CODE_CHARS:
        return None
    if "`include" in code or "$readmem" in code:   # needs files we don't have
        return None
    return {**sample, "spec": spec, "code": code}


# ----------------------------------------------------------------------------
# 3. Dedup
# ----------------------------------------------------------------------------

def normalize_code(code):
    """Same code with different comments/spacing/module name -> same string."""
    code = strip_comments(code)
    code = re.sub(r"\bmodule\s+\w+", "module M", code)
    return re.sub(r"\s+", " ", code).strip().lower()


def shingles(code, n=5):
    """Set of every run of 5 consecutive tokens (used to measure similarity)."""
    tokens = re.findall(r"\w+|[^\w\s]", normalize_code(code))
    return {" ".join(tokens[i:i + n]) for i in range(max(len(tokens) - n + 1, 1))}


def dedup(samples, similarity=0.85):
    # exact duplicates: hash of the normalized code
    seen, unique = set(), []
    for s in samples:
        h = hashlib.md5(normalize_code(s["code"]).encode()).hexdigest()
        if h not in seen:
            seen.add(h)
            unique.append(s)
    # near duplicates: MinHash estimates Jaccard similarity of the shingle sets
    from datasketch import MinHash, MinHashLSH
    index, kept = MinHashLSH(threshold=similarity, num_perm=64), []
    for i, s in enumerate(unique):
        mh = MinHash(num_perm=64)
        for sh in shingles(s["code"]):
            mh.update(sh.encode())
        if not index.query(mh):          # nothing similar kept so far
            index.insert(str(i), mh)
            kept.append(s)
    print(f"dedup: {len(samples)} -> {len(unique)} (exact) -> {len(kept)} (near)")
    return kept


# ----------------------------------------------------------------------------
# 4. Compile filter
# ----------------------------------------------------------------------------

def compiles(code):
    return compile_check(code, timeout=15).ok


# ----------------------------------------------------------------------------
# 5. Decontamination
# ----------------------------------------------------------------------------

BOILERPLATE = re.compile(
    r"I would like you to implement a module named TopModule with the following\s+"
    r"interface\.\s+All input and output ports are one bit unless otherwise\s+specified\.")


def word_ngrams(text, n=10):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def build_contamination_check(bench_dirs):
    """A sample is contaminated if its spec shares any 10-word sequence with a
    benchmark question, or its code is identical to a benchmark solution."""
    bench_ngrams, bench_code = set(), set()
    for d in bench_dirs:
        for prompt_file in Path(d).glob("*_prompt.txt"):
            bench_ngrams |= word_ngrams(BOILERPLATE.sub("", prompt_file.read_text()))
            ref = Path(str(prompt_file).replace("_prompt.txt", "_ref.sv")).read_text()
            bench_code.add(normalize_code(ref))

    def check(sample):
        if word_ngrams(sample["spec"]) & bench_ngrams:
            return "copied benchmark text"
        if normalize_code(sample["code"]) in bench_code:
            return "copied benchmark solution"
        return None
    return check


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", nargs="+", default=["rtlcoder", "origen", "openrtlset"])
    ap.add_argument("--bench", nargs="*", default=[], help="benchmark folders to decontaminate against")
    ap.add_argument("--cap", nargs="*", default=["rtlcoder=20000", "origen=35000", "openrtlset=25000"],
                    help="max samples kept per source")
    ap.add_argument("--val-size", type=int, default=500)
    ap.add_argument("--cache", default=str(ROOT / "data" / "raw"))
    ap.add_argument("--out", default=str(ROOT / "data" / "processed"))
    args = ap.parse_args()
    cache = Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    stats = Counter()

    # 1 + 2: load and clean
    samples = []
    for name in args.sources:
        for raw in LOADERS[name](cache):
            stats[f"{name}/raw"] += 1
            s = clean(raw)
            if s:
                samples.append(s)
                stats[f"{name}/clean"] += 1
        print(f"{name}: {stats[f'{name}/raw']} raw, {stats[f'{name}/clean']} after cleaning")

    # 3: dedup
    samples = dedup(samples)
    gc.collect()

    # 4 + 5 + 6: go through the samples in random order, in batches; keep a sample
    # if it compiles and isn't copied from a benchmark, until each source's cap is
    # full. Stopping early saves time: we never compile more than we need.
    caps = {k: int(v) for k, v in (c.split("=") for c in args.cap)}
    check = build_contamination_check(args.bench) if args.bench else (lambda s: None)
    random.Random(42).shuffle(samples)
    sources = {s["source"] for s in samples}
    per_source, final = Counter(), []

    def all_full():
        return all(src in caps and per_source[src] >= caps[src] for src in sources)

    # Threads, not processes: the real work runs inside iverilog (a separate
    # program), and threads share memory instead of copying ~300k samples into
    # every worker (that copying ran out of RAM on Kaggle).
    workers = 2 * (os.cpu_count() or 2)
    with ThreadPoolExecutor(workers) as pool:
        for start in range(0, len(samples), BATCH):
            batch = [s for s in samples[start:start + BATCH]
                     if per_source[s["source"]] < caps.get(s["source"], 10 ** 9)]
            ok = list(pool.map(compiles, [s["code"] for s in batch]))
            for s, good in zip(batch, ok):
                src = s["source"]
                stats[f"{src}/compile_checked"] += 1
                if not good:
                    continue
                stats[f"{src}/compiles"] += 1
                reason = check(s)
                if reason:
                    stats[f"removed/{reason}"] += 1
                elif per_source[src] < caps.get(src, 10 ** 9):
                    per_source[src] += 1
                    final.append(s)
            print(f"checked {min(start + BATCH, len(samples))}/{len(samples)}  kept: "
                  + ", ".join(f"{k}={v}" for k, v in sorted(per_source.items())), flush=True)
            if all_full():
                print("all sources reached their cap; stopping early")
                break
    del samples
    for name, n in per_source.items():
        stats[f"{name}/final"] = n

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    splits = {"val": final[:args.val_size], "train": final[args.val_size:]}
    for split, rows in splits.items():
        with open(out / f"{split}.jsonl", "w") as f:
            for s in rows:
                f.write(json.dumps(training_example(s["spec"], s["code"])) + "\n")
        stats[split] = len(rows)
    (out / "stats.json").write_text(json.dumps(dict(sorted(stats.items())), indent=2))
    print(json.dumps(dict(sorted(stats.items())), indent=2))


if __name__ == "__main__":
    main()
