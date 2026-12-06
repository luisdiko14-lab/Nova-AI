from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from threading import Lock


log = logging.getLogger("nova.runtime")
_lock = Lock()
_text_cache = {}
_image_pipeline = None


def _model_dir(name: str) -> Path | None:
    raw = os.getenv(f"NOVA_{name.upper()}_MODEL_DIR", "").strip()
    path = Path(raw).resolve() if raw else None
    return path if path and path.is_dir() else None


def _load_text(model_key: str):
    import torch
    if model_key in _text_cache:
        return _text_cache[model_key]
    with _lock:
        if model_key in _text_cache:
            return _text_cache[model_key]
        folder = _model_dir(model_key)
        if folder is None:
            return None
        if model_key == "lite":
            from safetensors.torch import load_model
            from training.nova_lite.train import NOVALite
            config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
            model = NOVALite(
                width=int(config.get("hidden_size", 640)),
                layers=int(config.get("layers", 6)),
                heads=int(config.get("attention_heads", 10)),
                context=int(config.get("max_sequence_length", 1024)),
            )
            weights = folder / config.get("weights_file", "nova-lite-1-30m.safetensors")
            load_model(model, str(weights), device="cpu")
            model.eval()
            _text_cache[model_key] = ("lite", model, None)
        else:
            from peft import PeftModel
            from transformers import AutoModelForCausalLM, AutoTokenizer
            meta_path = folder / "nova-training-config.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            base_id = meta["base_model"]
            tokenizer = AutoTokenizer.from_pretrained(folder / "final-adapter", local_files_only=True)
            base = AutoModelForCausalLM.from_pretrained(base_id, torch_dtype=torch.float32, low_cpu_mem_usage=True)
            model = PeftModel.from_pretrained(base, folder / "final-adapter")
            model.eval()
            _text_cache[model_key] = ("transformers", model, tokenizer)
        log.info("Loaded trained NOVA %s model from %s", model_key, folder)
        return _text_cache[model_key]


def trained_model_status(model_key: str) -> bool:
    if model_key == "image":
        folder = _model_dir("image")
        return bool(folder and (folder / "pytorch_lora_weights.safetensors").is_file())
    try:
        return _load_text(model_key) is not None
    except Exception:
        log.exception("Unable to load trained NOVA %s model", model_key)
        return False


def generate_text(model_key: str, messages: list[dict], max_new_tokens: int, temperature: float) -> str | None:
    import torch
    loaded = _load_text(model_key)
    if loaded is None:
        return None
    kind, model, tokenizer = loaded
    prompt = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages) + "\nASSISTANT:"
    if kind == "lite":
        ids = list(prompt.encode("utf-8"))[-1023:]
        device = next(model.parameters()).device
        generated = []
        with torch.inference_mode():
            for _ in range(max_new_tokens):
                context = torch.tensor([ids[-model.context:]], dtype=torch.long, device=device)
                logits, _ = model(context)
                next_logits = logits[0, -1, :]
                if temperature <= 0:
                    next_id = int(torch.argmax(next_logits).item())
                else:
                    probs = torch.softmax(next_logits / max(temperature, 1e-5), dim=-1)
                    next_id = int(torch.multinomial(probs, 1).item())
                if next_id == 257:
                    break
                if next_id <= 255:
                    generated.append(next_id)
                ids.append(next_id)
        return bytes(generated).decode("utf-8", errors="replace").strip()
    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=min(int(tokenizer.model_max_length), 2048))
    device = next(model.parameters()).device
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with torch.inference_mode():
        output = model.generate(
            **inputs, max_new_tokens=max_new_tokens,
            do_sample=temperature > 0, temperature=max(temperature, 1e-5),
            pad_token_id=tokenizer.eos_token_id,
        )
    return tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def generate_trained_image(prompt: str):
    import torch
    global _image_pipeline
    folder = _model_dir("image")
    if folder is None:
        return None
    with _lock:
        if _image_pipeline is None:
            from diffusers import StableDiffusionPipeline
            pipe = StableDiffusionPipeline.from_pretrained(
                "runwayml/stable-diffusion-v1-5", torch_dtype=torch.float32,
                safety_checker=None, requires_safety_checker=False,
            )
            pipe.load_lora_weights(str(folder))
            pipe.to("cpu")
            _image_pipeline = pipe
    return _image_pipeline(prompt, num_inference_steps=20).images[0]
