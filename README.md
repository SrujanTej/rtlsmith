# RTLSmith: plain-English requirements to working Verilog

RTLSmith fine-tunes a small open code model (Qwen2.5-Coder 3B/7B) to write
Verilog from a specification, including product-style requirements such as
*"beep if the engine is running and the driver hasn't buckled up"*. Every
answer is checked by **simulating it with a testbench**, not by comparing text.

Everything runs on free GPUs (Kaggle / Colab T4).

## Results

> Filled in from `python scripts/compare.py results` (notebook 3).

| Benchmark | Model | pass@1 | compile rate | pass@1 after repair |
|---|---|---|---|---|
| VerilogEval v2 (156 problems) | Qwen2.5-Coder-7B-Instruct | | | |
| VerilogEval v2 (156 problems) | **RTLSmith-7B** | | | |
| UseCaseBench (15 problems) | Qwen2.5-Coder-7B-Instruct | | | |
| UseCaseBench (15 problems) | **RTLSmith-7B** | | | |

*pass@1*: share of problems whose design passes the testbench on the first
try (greedy decoding). *After repair*: up to 2 retries with the compiler's
error messages.

## How it works

```
public datasets ──► clean ─► dedup ─► compiles? ─► not copied from benchmarks? ──► ~50k training pairs
                                                                                        │
Qwen2.5-Coder (4-bit) + LoRA adapters ◄──────────── QLoRA fine-tuning ◄──────────────────┘
        │
        ▼
spec ─► model ─► Verilog ─► iverilog compile ──errors──► back to the model (max 2 times)
                                   │ ok
                                   ▼
                       simulate with testbench ─► pass / fail
```

1. **Data** (`data/build_dataset.py`): RTLCoder, OriGen and OpenRTLSet. Only
   code that compiles on its own is kept (only 56% of RTLCoder's does).
   Duplicates are removed, and so is anything copied from the benchmarks: 340
   RTLCoder samples contained text from HDLBits, the source of VerilogEval.
2. **Training** (`scripts/train.py`): QLoRA, rank 32, 1 epoch, loss on the
   code only. Checkpoints go to the Hugging Face Hub every 100 steps, so
   training continues across Kaggle's 12-hour sessions.
3. **Evaluation** (`scripts/run_eval.py`):
   - **VerilogEval v2** (NVIDIA): 156 spec-to-RTL problems, scored with the
     same compiler flags and pass/fail rules as the official harness.
   - **UseCaseBench** (`benchmarks/`): 15 requirement-style problems (car
     chime, seatbelt reminder, traffic light, vending machine, debouncer, UART,
     keypad lock, FIFO, arbiter…). Every reference passes, and all 29 planted
     bugs are caught by the testbenches.
4. **Self-repair** (`rtlsmith/repair.py`): compiler errors are fed back to
   the model. Test results are never fed back, so the score stays fair.

A full explanation of every file and design choice is in
[`docs/EXPLAINED.md`](docs/EXPLAINED.md).

## Project layout

```
rtlsmith/       verilog.py (compile/simulate), benchmark.py (scoring),
                generate.py (run a model), repair.py, prompts.py
data/           build_dataset.py
benchmarks/     UseCaseBench problems, testbench generator, checker
scripts/        train.py, run_eval.py, compare.py, failure_report.py, export_gguf.py
notebooks/      0_baseline, 1_build_dataset, 2_train, 3_evaluate (Kaggle/Colab)
app/            Gradio demo
tests/          unit tests (no GPU needed)
```

## Running it

**Baseline first:** `notebooks/0_baseline.ipynb` scores the untrained model in
one Kaggle/Colab session (no token needed).

**Training and evaluation:** run the notebooks in `notebooks/` on Kaggle,
in order 1 → 2 → 3.

**Locally** (tests, benchmark check, demo):

```bash
pip install -r requirements.txt     # plus Icarus Verilog 12
bash scripts/get_verilogeval.sh
python -m pytest -q tests
python benchmarks/build_usecase.py
```

**Demo on a laptop** with the exported GGUF model and Ollama:

```bash
ollama create rtlsmith -f Modelfile      # Modelfile: FROM ./rtlsmith-q4_k_m.gguf
OPENAI_BASE_URL=http://localhost:11434/v1 python app/app.py --model rtlsmith
```

## Notes

- **VerilogEval ceiling is 97.4%:** 4 of 156 problems fail even with the
  official reference solution (3 hit the testbench's cycle limit, 1 has a
  port mismatch), in the official harness too.
- **Licenses:** code MIT. Datasets keep their own licenses (OriGen GPL-3.0,
  OpenRTLSet Apache-2.0, RTLCoder research use); trained weights are for
  research use.

## Background

This rebuilds an earlier team project ("LLMs for Automated Verilog RTL Code
Generation", CodeGen-2B). That version scored outputs by word overlap and
had no testbench; RTLSmith replaces this with simulation-based evaluation.

Builds on: VerilogEval (NVIDIA), RTLCoder (HKUST), OriGen, OpenRTLSet,
Qwen2.5-Coder, Unsloth.
