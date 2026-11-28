"""Merge the LoRA adapter and export a 4-bit GGUF for llama.cpp / Ollama.

  python scripts/export_gguf.py --model unsloth/Qwen2.5-Coder-7B-Instruct-bnb-4bit \
      --adapter YOU/rtlsmith-7b-lora --hub-repo YOU/rtlsmith-7b-gguf

On the laptop:  ollama create rtlsmith -f Modelfile   (see README "Run locally")
"""
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--quant", default="q4_k_m")
    ap.add_argument("--out", default="gguf")
    ap.add_argument("--hub-repo", default="")
    a = ap.parse_args()

    from unsloth import FastLanguageModel
    model, tok = FastLanguageModel.from_pretrained(a.adapter, max_seq_length=4096,
                                                   load_in_4bit=True)
    model.save_pretrained_gguf(a.out, tok, quantization_method=a.quant)
    if a.hub_repo:
        model.push_to_hub_gguf(a.hub_repo, tok, quantization_method=a.quant, private=True)
    print(f"GGUF written to {a.out}/")


if __name__ == "__main__":
    main()
