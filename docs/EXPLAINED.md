# RTLSmith explained

Read this before any interview. If you can explain every section here in your
own words, you can defend the project.

---

## 1. The project in five sentences

1. Large language models can write Python well, but they are weak at Verilog because there is much less Verilog on the internet.
2. I took a small open code model (Qwen2.5-Coder-3B) and fine-tuned it on 74,030 public examples of *specification → Verilog code*.
3. Before training, I cleaned that data: I kept only code that actually compiles, removed duplicates, and removed anything copied from the benchmarks (otherwise the scores would be fake).
4. I don't judge the output by how similar the text looks. I **simulate** it with a testbench and check that the circuit behaves correctly, on NVIDIA's VerilogEval benchmark and on UseCaseBench, 15 real-world problems written for this project.
5. At inference time, if the code doesn't compile, the compiler's error messages go back to the model and it tries again (self-repair).

---

## What I found (results)

| | VerilogEval (156) | | UseCaseBench (15) | |
|---|---|---|---|---|
| | Base 3B | Fine-tuned 3B | Base 3B | Fine-tuned 3B |
| Passes (pass@1) | 17.9% | **42.9%** | 1 / 15 | **6 / 15** |
| Compiles | 71.8% | **95.5%** | 80.0% | **93.3%** |
| Async reset where sync was asked | 26 of 38 | 7 of 38 | 13 of 13 | 0 of 13 |
| Share of attempts failing on logic | 54% | 53% | 73% | 53% |

How to explain it in one breath:
1. **Fine-tuning works:** correctness more than doubled, and almost everything compiles now.
2. **The base model ignored a requirement in the spec** (synchronous reset) and the fine-tuned model follows it. But fixing *only* the reset in the base model's failures rescued just 3 + 2 designs; most had other logic bugs too. So "reset issue" was a symptom, not the main cause.
3. **What's left is logic, not syntax.** More than half of attempts still fail on behaviour, and compiler repair adds nothing anymore, because a compiler can't see wrong behaviour. That is exactly why my research plan proposes simulation feedback and a failure taxonomy.

---

## 2. Why each decision

| Decision | Why |
|---|---|
| **Qwen2.5-Coder** as the base model | One of the strongest open code models at small sizes (the 7B is Apache-2.0; check the 3B's license before any commercial use). A 3B/7B model fits on a free 16 GB GPU. |
| **QLoRA** instead of full fine-tuning | Full fine-tuning a 7B model needs ~100+ GB of GPU memory. QLoRA loads the model in 4-bit (~5 GB) and trains only small adapter matrices (~1% of the parameters), so it runs on a free T4. |
| **Icarus Verilog (iverilog)** | Free, open-source simulator, and it is what VerilogEval uses, so my numbers are comparable to published ones. |
| **Simulation instead of BLEU/word overlap** | Two pieces of code can look very different and both be correct, or look almost identical and one be wrong (`<` vs `<=`). Only running the circuit tells you. My old team project used word overlap; this is the main thing I fixed. |
| **Compile filter on training data** | Only 58% of RTLCoder's and 62% of OpenRTLSet's samples compile on their own (OriGen: 98%, its authors already filtered it). Training on broken code teaches broken code. |
| **Decontamination** | Public datasets contain text copied from HDLBits, the website VerilogEval's problems come from. If the model trained on the test questions, a high score would mean nothing. I removed 525 such samples across the three datasets (340 from RTLCoder alone). |
| **My own benchmark (UseCaseBench)** | VerilogEval asks textbook questions. I wanted to test the actual goal: requirements written the way an engineer describes a product ("beep if the driver hasn't buckled up"). |
| **Repair uses only compiler errors** | If I gave the model the testbench result, I would be leaking the answer. Compiler errors only describe the model's own code, so the repaired score is still fair. |

---

## 3. What each file does

**`rtlsmith/verilog.py`: talking to the simulator**
- `extract_code()`: the model writes text like "Here is your code: ```verilog ... ```". This pulls out just the Verilog.
- `compile_check()`: runs `iverilog` on the code alone and returns OK or the error lines.
- `run_testbench()`: compiles the model's design together with a testbench and a reference design, runs the simulation, and reads the line `Mismatches: N in M samples`. N = 0 means pass.
- `_classify()`: turns the log into a failure category (syntax error, timeout, wrong output…). It uses the same rules as VerilogEval's official script, so my results match theirs.

**`rtlsmith/prompts.py`: one prompt format**
The same system message and chat format are used for training, evaluation and the demo. If training and testing used different formats, the model would get worse for reasons that have nothing to do with Verilog.

**`rtlsmith/benchmark.py`: scoring**
Loads problems (each one is `_prompt.txt`, `_ref.sv`, `_test.sv`), runs every answer through `run_testbench`, and computes **pass@k**.

**`rtlsmith/generate.py`: running the model**
Two options: on a GPU with Hugging Face transformers (loading my LoRA adapter on top of the base model), or through an OpenAI-style API, which is how the demo talks to Ollama on my laptop.

**`rtlsmith/repair.py`: self-repair loop**
Generate → compile → if errors, add the old answer and the errors to the chat → generate again. At most 2 extra rounds.

**`data/build_dataset.py`: making the training data**
Load → clean → dedup → compile filter → decontaminate → save. Explained in detail in section 4.

**`benchmarks/`: UseCaseBench**
- `usecase_problems.py`: 15 problems. Each has a story-style spec, a reference solution, and "mutants" (small bugs I planted on purpose).
- `tbgen.py`: generates a testbench automatically. Every clock cycle it gives random inputs to both my reference and the model's design and compares the outputs.
- `build_usecase.py`: checks that every reference passes and every mutant **fails**. If a buggy design passed, the test would be too weak.

**`scripts/`**
- `train.py`: QLoRA training with Unsloth, with automatic resume from the Hugging Face Hub.
- `run_eval.py`: generate + score a model on a benchmark.
- `compare.py`: prints the results table.
- `failure_report.py`: counts failure categories (syntax error, functional mismatch, …) for every run.
- `reset_analysis.py`: for designs that use an asynchronous reset when the spec asks for a synchronous one, changes only the reset style and re-tests, to see whether the reset was the only bug.
- `export_gguf.py`: converts the model to a 4-bit file for running on a laptop.

**`notebooks/`**: Kaggle notebooks 0 (baseline of the untrained model), 1 (data), 2 (train), 3 (evaluate).

**`results/`**: every run's generated code, scores, failure breakdown and reset analysis. Anyone can re-score them with `scripts/run_eval.py --score-only`.

**`app/app.py`**: Gradio web demo: type a requirement, get Verilog, see whether it compiles.

---

## 4. Concepts you must be able to explain

**Fine-tuning vs. training from scratch.** The base model already knows programming and English. Fine-tuning continues training on my Verilog examples so it gets better at this one task. Training from scratch would need thousands of GPUs.

**LoRA.** A weight matrix W in the model is huge (e.g. 3584×3584). Instead of changing W, LoRA learns two thin matrices A (3584×32) and B (32×3584) and uses W + B·A. 32 is the *rank* `r`. Only A and B are trained, so far fewer numbers need gradients and optimizer memory.

**QLoRA.** LoRA plus storing the frozen W in 4-bit (NF4) instead of 16-bit. That cuts memory about 4×, which is why 7B fits on a T4.

**Loss only on the answer.** Each training example is a chat: system message, user spec, assistant code. I only compute the loss on the assistant's code (`train_on_responses_only`). The model doesn't need to learn to *write specs*, only to answer them.

**Chat template.** Qwen expects text like `<|im_start|>user\n...<|im_end|>`. `apply_chat_template` converts my message lists into that exact format.

**Hyperparameters I chose.** Learning rate 2e-4 (standard for LoRA), cosine schedule with 3% warmup, 1 epoch (more epochs on this much data tends to overfit), max length 2048 tokens. Unsloth **packs** several short examples into each 2,048-token row (74,030 examples became 26,698 rows), so each step uses 2 rows × 3 gradient-accumulation steps, about 16 examples per step: 4,450 steps in total, about 20 GPU-hours on a T4.

**Checkpoint resume.** Every 100 steps the trainer saves the adapter, optimizer state, learning-rate scheduler and step count, and uploads them to the Hub. On restart, `resume_from_checkpoint` reloads all of it, so training continues exactly where it stopped. That's how a 15-hour run fits into 12-hour Kaggle sessions.

**Testbench.** A Verilog module that drives inputs into the design and checks its outputs. Mine compare the model's design against a reference design on hundreds of random input cycles.

**pass@1.** The fraction of problems solved on the first try. With greedy decoding (temperature 0) there is one answer per problem, so pass@1 = solved / total. The general pass@k formula estimates "probability that at least one of k samples is correct" from n samples.

**MinHash / near-duplicates.** Split code into overlapping 5-token pieces ("shingles"). Two programs are similar if they share most pieces (Jaccard similarity = shared / total). Comparing every pair of 300k programs is too slow, so MinHash makes a short signature per program and LSH quickly finds pairs with similar signatures. I drop samples with ≥ 0.85 similarity to one already kept.

**Decontamination.** If a training spec shares any 10-word sequence with a benchmark question, or its code is identical to a benchmark solution, it is removed.

**Mutation testing (for my benchmark).** To prove my testbenches are strong enough, I made small bugs (e.g. `<` → `<=`, forgetting a reset condition) and checked that the testbench catches every one. All 29 are caught.

---

## 5. Questions professors are likely to ask

**Q: What exactly did you contribute? Fine-tuning a model is just running a script.**
A: Three things beyond running a script: (1) a data pipeline with compile filtering and decontamination, where I found that public Verilog datasets contain benchmark text; (2) a simulation-based evaluation that reproduces VerilogEval's official pass/fail rules, plus my own benchmark of 15 requirement-style problems with mutation-tested testbenches; (3) measuring how much fine-tuning and compiler-feedback repair each help.

**Q: How do you know the improvement is not just memorization of the test set?**
A: Decontamination (section 4). And UseCaseBench is new, written for this project, so it can't be in any public training set.

**Q: Why not just use GPT-4 / Claude?**
A: For chip companies, sending proprietary RTL to an external API is often not allowed. A small model that runs locally (even on my laptop GPU) solves that. Also, the point is to study *how* to make a small model good at a low-resource language.

**Q: What is the difference between syntax correctness and functional correctness?**
A: Syntax = it compiles. Functional = it does the right thing. A counter that counts to 9 instead of 10 compiles perfectly. I measure both: compile rate and pass rate.

**Q: Why does the reference solution not get 100% on VerilogEval?**
A: 4 of the 156 problems fail even with NVIDIA's own reference solution in the official harness: three hit the testbench's cycle limit and one has a port mismatch. So 97.4% is the ceiling.

**Q: What does the repair loop add, and isn't it cheating?**
A: It fixes answers that don't compile (missing semicolon, wrong declaration). It is not cheating because it only sees compiler errors about its own code, never the test results. I report scores with and without repair separately.

**Q: Why LoRA rank 32? Why one epoch?**
A: Rank 32 is a common middle value: 8–16 can be too small for learning a new language style, and 64+ costs more memory for little gain. One epoch because with 74k examples, more passes risk overfitting; the validation loss was still falling steadily, so the model was not overfitting. (Even better answer: show the 3B ablation if you ran it.)

**Q: What are the limitations?**
A: (1) The training data's specs are mostly LLM-written, so some are vague or slightly wrong. (2) Compiling doesn't mean the training code is functionally correct; I check syntax, not behaviour, for training data. (3) Single-module designs only; no multi-file projects. (4) UseCaseBench has 15 problems, which is small.

**Q: What would you do next?**
A: Generate testbenches for the training data and keep only functionally verified samples (like the VeriCoder paper); reinforcement learning with simulation pass/fail as the reward; adding synthesis checks (area, timing) with Yosys.

**Q: How was the old team project different?**
A: The old version used CodeGen-2B, scored output by word overlap (it compared the answer with itself, so the score was always 1.0), never showed the generated code, and had no test bench. This version fixes all of these.

---

## 6. Make it yours (do these yourself)

Doing these by hand means you'll truly know the code:

1. **Add 3 UseCaseBench problems** (e.g. washing-machine controller, stopwatch, elevator request latch) in `benchmarks/usecase_problems.py`, with at least 2 mutants each, then run `python benchmarks/build_usecase.py`.
2. **Break something on purpose:** remove the compile filter (comment out step 4 in `build_dataset.py`), retrain the 3B, and compare. That's a real ablation for your report.
3. **Change one hyperparameter** (e.g. `--lora-r 16`) and compare.
4. **Read `tbgen.py` line by line** and write a testbench by hand for one problem.
5. **Run the demo on your laptop** and try 10 of your own prompts. Note where it fails.
