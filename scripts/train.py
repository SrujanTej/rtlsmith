"""Fine-tune Qwen2.5-Coder with QLoRA on one free GPU (Kaggle/Colab T4).

QLoRA = the base model is loaded in 4-bit (so a 7B model fits in 16 GB) and
frozen; we only train small LoRA adapter matrices added to each layer.

Resuming: every --save-steps steps the trainer uploads a checkpoint (adapter,
optimizer state, step number) to a private Hugging Face repo. If the session
dies, running the same command again downloads that checkpoint and continues.

  python scripts/train.py --model unsloth/Qwen2.5-Coder-3B-Instruct-bnb-4bit \
      --hub-repo YOUR_HF_USERNAME/rtlsmith-3b-lora
"""
import argparse
import os
from pathlib import Path

# Unsloth must be imported before transformers/trl
from unsloth import FastLanguageModel
from unsloth.chat_templates import train_on_responses_only
import torch
from datasets import load_dataset
from huggingface_hub import snapshot_download
from trl import SFTConfig, SFTTrainer


def download_last_checkpoint(hub_repo, output_dir):
    """Return the path of the last checkpoint on the Hub, or None on the first run."""
    try:
        path = snapshot_download(hub_repo, allow_patterns=["last-checkpoint/*"],
                                 local_dir=os.path.join(output_dir, "from_hub"))
    except Exception:
        return None                                   # repo doesn't exist yet
    checkpoint = Path(path) / "last-checkpoint"
    return str(checkpoint) if (checkpoint / "trainer_state.json").exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--hub-repo", required=True)
    ap.add_argument("--data", default="data/processed")
    ap.add_argument("--output-dir", default="outputs")
    ap.add_argument("--max-seq-len", type=int, default=2048)
    ap.add_argument("--lora-r", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max-steps", type=int, default=-1, help="for quick tests")
    ap.add_argument("--save-steps", type=int, default=100)
    args = ap.parse_args()

    # 1. base model in 4-bit + LoRA adapters on every attention and MLP projection
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.model, max_seq_length=args.max_seq_len, load_in_4bit=True)
    model = FastLanguageModel.get_peft_model(
        model, r=args.lora_r, lora_alpha=args.lora_r, lora_dropout=0,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
        use_gradient_checkpointing="unsloth")

    # 2. data: turn each chat into one string with Qwen's chat template
    data = load_dataset("json", data_files={"train": f"{args.data}/train.jsonl",
                                            "val": f"{args.data}/val.jsonl"})
    data = data.map(lambda ex: {"text": tokenizer.apply_chat_template(ex["messages"], tokenize=False)},
                    remove_columns=["messages"])

    # 3. training settings. Effective batch = 2 x 8 = 16 examples per step.
    config = SFTConfig(
        output_dir=args.output_dir,
        dataset_text_field="text",
        max_seq_length=args.max_seq_len,
        per_device_train_batch_size=2,
        gradient_accumulation_steps=8,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        optim="adamw_8bit",
        fp16=not torch.cuda.is_bf16_supported(),   # T4 has no bf16
        bf16=torch.cuda.is_bf16_supported(),
        logging_steps=10,
        eval_strategy="steps",
        eval_steps=200,
        save_strategy="steps",
        save_steps=args.save_steps,
        save_total_limit=2,
        push_to_hub=True,
        hub_model_id=args.hub_repo,
        hub_strategy="checkpoint",       # keep the latest checkpoint on the Hub
        hub_private_repo=True,
        report_to="none",
    )
    trainer = SFTTrainer(model=model, tokenizer=tokenizer, args=config,
                         train_dataset=data["train"], eval_dataset=data["val"])
    # compute the loss only on the answer (the code), not on the question
    trainer = train_on_responses_only(trainer,
                                      instruction_part="<|im_start|>user\n",
                                      response_part="<|im_start|>assistant\n")

    # 4. train, resuming if a checkpoint exists
    checkpoint = download_last_checkpoint(args.hub_repo, args.output_dir)
    print("Resuming from", checkpoint) if checkpoint else print("Starting fresh")
    trainer.train(resume_from_checkpoint=checkpoint)

    # 5. save the final adapter (a few hundred MB) to the Hub
    model.push_to_hub(args.hub_repo, private=True)
    tokenizer.push_to_hub(args.hub_repo, private=True)
    print("Done. Adapter uploaded to", args.hub_repo)


if __name__ == "__main__":
    main()
