# RTLSmith: plain-English requirements to working Verilog

RTLSmith fine-tunes a small open code model (Qwen2.5-Coder-3B) to write
Verilog from a specification, including product-style requirements such as
*"beep if the engine is running and the driver hasn't buckled up"*. Every
answer is checked by **simulating it with a testbench**, not by comparing text.

Everything runs on free GPUs (Kaggle / Colab T4).

## Results

| Benchmark | Model | pass@1 | Compile rate | pass@1 after repair |
|---|---|---|---|---|
| VerilogEval v2 (156 problems) | Qwen2.5-Coder-3B-Instruct (base) | 17.9% | 71.8% | 19.9% |
| VerilogEval v2 (156 problems) | **RTLSmith-3B (fine-tuned)** | **42.9%** | **95.5%** | 42.9% |
| UseCaseBench (15 problems) | Qwen2.5-Coder-3B-Instruct (base) | 1 / 15 | 80.0% | 1 / 15 |
| UseCaseBench (15 problems) | **RTLSmith-3B (fine-tuned)** | **6 / 15** | **93.3%** | 6 / 15 |

*pass@1*: share of problems whose design passes the testbench on the first
try (greedy decoding). *After repair*: up to 2 retries with the compiler's
error messages. Both models are scored with the same 4-bit weights, prompts
and harness. Raw generations and scores are in [`results/`](results/).

### Findings

- **Fine-tuning on verified data more than doubles correctness.** VerilogEval
  pass@1 rises from 17.9% to 42.9%, and the compile rate from 71.8% to 95.5%.
- **The base model ignores the required reset style; the fine-tuned model
  follows it.** When a spec asks for a synchronous reset, the base model
  wrote an asynchronous one in 26 of 38 VerilogEval problems and in all 13
  UseCaseBench problems with a reset. After fine-tuning: 7 of 38 and 0 of 13.
  Fixing *only* the reset style in the base model's failed designs rescues
  just 3 and 2 of them; most also contain logic bugs
  ([`scripts/reset_analysis.py`](scripts/reset_analysis.py)).
- **Most remaining failures are about behaviour, not syntax.** After
  fine-tuning, 53% of attempts still fail on functional mismatches, and
  compiler-feedback repair no longer adds anything because 95% of the code
  already compiles. Feedback from simulation is the obvious next step.
- **Public Verilog data is noisy and leaks benchmark questions.** Only 58% of
  RTLCoder and 62% of OpenRTLSet samples compile on their own (OriGen: 98%),
  and 525 samples copy text or code from the benchmarks. All of them are
  removed before training.

## How it works

```
public datasets ──► clean ─► dedup ─► compiles? ─► not copied from benchmarks? ──► 74,030 training pairs
                                                                                        │
Qwen2.5-Coder (4-bit) + LoRA adapters ◄──────────── QLoRA fine-tuning ◄──────────────────┘
        │
        ▼
spec ─► model ─► Verilog ─► iverilog compile ──errors──► back to the model (max 2 times)
                                   │ ok
                                   ▼
                       simulate with testbench ─► pass / fail
```

1. **Data** (`data/build_dataset.py`): RTLCoder, OriGen and OpenRTLSet.
   Samples are deduplicated (exact and MinHash), kept only if they compile on
   their own with Icarus Verilog, and dropped if they copy benchmark text or
   solutions. Result: 74,030 training and 500 validation pairs.
2. **Training** (`scripts/train.py`): QLoRA (rank 32) on
   Qwen2.5-Coder-3B-Instruct, one epoch, loss on the code only. Short examples
   are packed into 2,048-token rows (about 16 examples per optimizer step,
   4,450 steps). Training took about 20 GPU-hours on a free T4, split across two
   Kaggle sessions via checkpoints on the Hugging Face Hub.
3. **Evaluation** (`scripts/run_eval.py`):
   - **VerilogEval v2** (NVIDIA): 156 spec-to-RTL problems, scored with the
     same compiler flags and pass/fail rules as the official harness.
   - **UseCaseBench** (`benchmarks/`): 15 requirement-style problems (car
     chime, seatbelt reminder, traffic light, vending machine, debouncer, UART,
     keypad lock, FIFO, arbiter…). Every reference passes, and all 29 planted
     bugs are caught by the testbenches.
4. **Self-repair** (`rtlsmith/repair.py`): compiler errors are fed back to
   the model. Test results are never fed back, so the score stays fair.
5. **Analysis** (`scripts/failure_report.py`, `scripts/reset_analysis.py`):
   failure categories per run, and a test of how many failures are caused
   only by the reset style.

A full explanation of every file and design choice is in
[`docs/EXPLAINED.md`](docs/EXPLAINED.md).

## Project layout

```
rtlsmith/       verilog.py (compile/simulate), benchmark.py (scoring),
                generate.py (run a model), repair.py, prompts.py
data/           build_dataset.py
benchmarks/     UseCaseBench problems, testbench generator, checker
scripts/        train.py, run_eval.py, compare.py, failure_report.py,
                reset_analysis.py, export_gguf.py
notebooks/      0_baseline, 1_build_dataset, 2_train, 3_evaluate (Kaggle/Colab)
results/        generations, scores and analyses for every run
app/            Gradio demo
tests/          unit tests (no GPU needed)
docs/           EXPLAINED.md: every file and design decision explained
```

## Running it

**Baseline:** `notebooks/0_baseline.ipynb` scores the untrained model in one
Kaggle/Colab session (no token needed).

**Training and evaluation:** run the notebooks in `notebooks/` on Kaggle,
in order 1 → 2 → 3.

**Locally** (tests, benchmark check, re-scoring saved results):

```bash
pip install -r requirements.txt     # plus Icarus Verilog 12
bash scripts/get_verilogeval.sh
python -m pytest -q tests
python benchmarks/build_usecase.py
python scripts/compare.py results
```

**Demo on a laptop** with the exported GGUF model and Ollama:

```bash
ollama create rtlsmith -f Modelfile      # Modelfile: FROM ./rtlsmith-q4_k_m.gguf
OPENAI_BASE_URL=http://localhost:11434/v1 python app/app.py --model rtlsmith
```

## Notes and limitations

- **VerilogEval ceiling is 97.4%:** 4 of 156 problems fail even with the
  official reference solution (3 hit the testbench's cycle limit, 1 has a
  port mismatch), in the official harness too.
- **UseCaseBench is small** (15 problems), so its results are reported as
  counts, not only percentages.
- **Training data is checked for compiling, not for behaviour**; some training
  samples may still be functionally wrong.
- **Licenses:** code MIT. Datasets keep their own licenses (OriGen GPL-3.0,
  OpenRTLSet Apache-2.0, RTLCoder research use); trained weights are for
  research use.

## Next steps

- Scale the same pipeline to Qwen2.5-Coder-7B.
- Feedback from simulation (tests the model writes itself) instead of compiler
  errors only, to target the functional failures.
- A systematic taxonomy of the remaining functional failures.

## Background

This rebuilds an earlier team project ("LLMs for Automated Verilog RTL Code
Generation", CodeGen-2B). That version scored outputs by word overlap and
had no testbench; RTLSmith replaces this with simulation-based evaluation.

Builds on: VerilogEval (NVIDIA), RTLCoder (HKUST), OriGen, OpenRTLSet,
Qwen2.5-Coder, Unsloth.
