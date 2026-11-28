"""Ways to run a model and get answers back.

  hf      Hugging Face transformers on a GPU (Kaggle/Colab), optionally with our
          LoRA adapter loaded on top of the base model.
  openai  Any server that speaks the OpenAI chat API. Ollama on the laptop
          provides one at http://localhost:11434/v1, so the demo app uses this.
"""
import os
from dataclasses import dataclass


@dataclass
class GenConfig:
    n: int = 1                 # answers per question
    temperature: float = 0.0   # 0 = greedy (always the most likely token)
    top_p: float = 0.95
    max_new_tokens: int = 1536


class HFBackend:
    def __init__(self, model, adapter=None, batch_size=8):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(adapter or model)
        self.tok.padding_side = "left"   # needed for batched generation
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token

        kwargs = {"device_map": "auto", "torch_dtype": torch.float16}
        if "bnb-4bit" not in model:      # unsloth "-bnb-4bit" models are already 4-bit
            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16)
        self.model = AutoModelForCausalLM.from_pretrained(model, **kwargs)
        if adapter:
            from peft import PeftModel
            self.model = PeftModel.from_pretrained(self.model, adapter)
        self.model.eval()
        self.batch_size = batch_size

    def generate(self, chats, cfg):
        """chats: list of message lists. Returns a list (one per chat) of cfg.n strings."""
        prompts = [self.tok.apply_chat_template(c, tokenize=False, add_generation_prompt=True)
                   for c in chats]
        results = []
        for i in range(0, len(prompts), self.batch_size):
            batch = self.tok(prompts[i:i + self.batch_size], return_tensors="pt",
                             padding=True).to(self.model.device)
            sampling = cfg.temperature > 0
            with self.torch.no_grad():
                out = self.model.generate(
                    **batch, max_new_tokens=cfg.max_new_tokens, do_sample=sampling,
                    temperature=cfg.temperature if sampling else None,
                    top_p=cfg.top_p if sampling else None,
                    num_return_sequences=cfg.n, pad_token_id=self.tok.pad_token_id)
            new_tokens = out[:, batch["input_ids"].shape[1]:]     # drop the prompt part
            texts = self.tok.batch_decode(new_tokens, skip_special_tokens=True)
            for j in range(0, len(texts), cfg.n):
                results.append(texts[j:j + cfg.n])
        return results


class OpenAIBackend:
    def __init__(self, model, base_url=None):
        from openai import OpenAI
        self.client = OpenAI(base_url=base_url or os.environ.get("OPENAI_BASE_URL"),
                             api_key=os.environ.get("OPENAI_API_KEY", "none"))
        self.model = model

    def generate(self, chats, cfg):
        results = []
        for chat in chats:
            answers = []
            for _ in range(cfg.n):
                r = self.client.chat.completions.create(
                    model=self.model, messages=chat, temperature=cfg.temperature,
                    top_p=cfg.top_p, max_tokens=cfg.max_new_tokens)
                answers.append(r.choices[0].message.content or "")
            results.append(answers)
        return results


def load_backend(kind, model, adapter=None):
    if kind == "hf":
        return HFBackend(model, adapter)
    if kind == "openai":
        return OpenAIBackend(model)
    raise ValueError(f"unknown backend {kind}")
