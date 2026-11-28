"""RTLSmith demo: describe a use case, get Verilog that is compile-checked
(and auto-repaired) with Icarus Verilog.

  # laptop, model served by Ollama (see README "Run locally")
  OPENAI_BASE_URL=http://localhost:11434/v1 python app/app.py --backend openai --model rtlsmith

  # GPU machine, adapter from the Hub
  python app/app.py --backend hf --model Qwen/Qwen2.5-Coder-7B-Instruct --adapter YOU/rtlsmith-7b-lora
"""
import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rtlsmith.generate import GenConfig, load_backend  # noqa: E402
from rtlsmith.prompts import build_messages  # noqa: E402
from rtlsmith.verilog import compile_check, extract_code, feedback_from_result  # noqa: E402

EXAMPLES = [
    "Design a car chime: beep when the engine is on and the seatbelt is unbuckled, or when "
    "the engine is on and a door or the trunk is open. Inputs engine_on, seatbelt_on, "
    "door_open, trunk_open; output beep.",
    "A parking garage with 20 spaces has entry and exit sensors that pulse for one clock "
    "cycle. Keep a count of cars, and assert full when all spaces are taken. Synchronous reset.",
    "Implement a UART transmitter, 8N1, 115200 baud from a 50 MHz clock.",
    "A traffic light controller for a crossing with a pedestrian button.",
]


def build_ui(backend, rounds_default=2):
    import gradio as gr

    def run(spec, rounds, temperature):
        cfg = GenConfig(n=1, temperature=temperature, max_new_tokens=2048)
        history, log = [], []
        for attempt in range(int(rounds) + 1):
            out = backend.generate([build_messages(spec, history)], cfg)[0][0]
            code = extract_code(out)
            res = compile_check(code)
            if res.ok:
                log.append(f"Attempt {attempt + 1}: compiles cleanly with iverilog ✅")
                break
            fb = feedback_from_result(res)
            log.append(f"Attempt {attempt + 1}: ❌ {fb}")
            history.append((out, fb))
        f = Path(tempfile.mkdtemp(), "design.v")
        f.write_text(code)
        return code, "\n\n".join(log), str(f)

    with gr.Blocks(title="RTLSmith") as ui:
        gr.Markdown("# RTLSmith\nDescribe the hardware you need. The model writes Verilog, "
                    "Icarus Verilog compiles it, and compiler errors are fed back for "
                    "automatic repair.")
        with gr.Row():
            with gr.Column():
                spec = gr.Textbox(label="Use case / specification", lines=8)
                rounds = gr.Slider(0, 4, value=rounds_default, step=1,
                                   label="Max repair rounds")
                temp = gr.Slider(0, 1, value=0.2, step=0.05, label="Temperature")
                go = gr.Button("Generate", variant="primary")
                gr.Examples(EXAMPLES, inputs=spec)
            with gr.Column():
                code = gr.Code(label="Verilog", language="verilog")
                status = gr.Markdown()
                file = gr.File(label="Download design.v")
        go.click(run, [spec, rounds, temp], [code, status, file])
    return ui


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="openai", choices=["hf", "openai"])
    ap.add_argument("--model", default="rtlsmith")
    ap.add_argument("--adapter")
    ap.add_argument("--share", action="store_true")
    a = ap.parse_args()
    build_ui(load_backend(a.backend, a.model, a.adapter)).launch(share=a.share)
