from __future__ import annotations
import argparse, json, os
from pathlib import Path
import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, DataCollatorForLanguageModeling, Trainer, TrainerCallback, TrainingArguments

class StepProgressCallback(TrainerCallback):
    def on_log(self, args, state, control, logs=None, **kwargs):
        if not state.is_world_process_zero or not logs:
            return
        loss = logs.get("loss")
        if loss is not None:
            print(f"Trained step {state.global_step}/{state.max_steps} | loss={loss:.4f}", flush=True)

def read_texts(folder: Path):
    files = sorted(folder.rglob("*.txt"))
    if not files:
        raise SystemExit(f"No licensed UTF-8 .txt data found in {folder}")
    texts = [p.read_text(encoding="utf-8").strip() for p in files]
    texts = [x for x in texts if x]
    if not texts:
        raise SystemExit("Training files are empty.")
    print(f"Loaded {len(texts)} files.")
    return texts

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", required=True)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--max-steps", type=int, default=3000)
    p.add_argument("--block-size", type=int, default=1024)
    p.add_argument("--batch-size", type=int, default=1)
    p.add_argument("--gradient-accumulation", type=int, default=16)
    p.add_argument("--learning-rate", type=float, default=2e-4)
    p.add_argument("--save-steps", type=int, default=250)
    p.add_argument("--resume-from-checkpoint", type=Path, default=None)
    p.add_argument("--lora-rank", type=int, default=32)
    a = p.parse_args()
    a.output_dir.mkdir(parents=True, exist_ok=True)
    has_cuda = torch.cuda.is_available()
    if not has_cuda:
        # Keep CPU workers responsive and avoid excessive thread oversubscription.
        torch.set_num_threads(max(1, int(os.environ.get("OMP_NUM_THREADS", "2"))))
    bf16 = has_cuda and torch.cuda.is_bf16_supported()
    dtype = (torch.bfloat16 if bf16 else torch.float16) if has_cuda else torch.float32
    device = "cuda" if has_cuda else "cpu"
    print(f"Training device: {device}; model: {a.model_id}")
    tokenizer = AutoTokenizer.from_pretrained(a.model_id, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    if has_cuda:
        qconfig = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True)
        model = AutoModelForCausalLM.from_pretrained(a.model_id, quantization_config=qconfig, device_map="auto", torch_dtype=dtype)
    else:
        # Standard GitHub-hosted runners have CPU only; load the selected small model in float32.
        model = AutoModelForCausalLM.from_pretrained(a.model_id, torch_dtype=torch.float32)
        model.to(device)
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=has_cuda)
    model = get_peft_model(model, LoraConfig(r=a.lora_rank, lora_alpha=a.lora_rank*2, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM", target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"]))
    if has_cuda and hasattr(model, "enable_input_require_grads"):
        model.enable_input_require_grads()
    model.print_trainable_parameters()
    raw = read_texts(a.data_dir)
    # Tokenize bounded text slices to avoid passing a multi-million-token corpus
    # to the tokenizer in one call. Training still uses packed causal-LM blocks.
    stream = []
    char_chunk_size = 8000
    for text_index, text in enumerate(raw, start=1):
        for offset in range(0, len(text), char_chunk_size):
            piece = text[offset:offset + char_chunk_size]
            ids = tokenizer(piece, add_special_tokens=False, truncation=False)["input_ids"]
            stream.extend(ids)
        stream.append(tokenizer.eos_token_id)
        print(f"Tokenized file {text_index}/{len(raw)}", flush=True)
    block = a.block_size
    samples = [{"input_ids":stream[i:i+block]} for i in range(0,len(stream)-block+1,block)]
    if len(samples) < 2:
        raise SystemExit(f"Not enough tokens for block_size={block}; add more data or reduce block size.")
    split = max(1,int(len(samples)*0.98))
    train_ds = Dataset.from_list(samples[:split])
    eval_ds = Dataset.from_list(samples[split:] or samples[-1:])
    args = TrainingArguments(output_dir=str(a.output_dir), max_steps=a.max_steps, per_device_train_batch_size=a.batch_size, per_device_eval_batch_size=1, gradient_accumulation_steps=a.gradient_accumulation, learning_rate=a.learning_rate, lr_scheduler_type="cosine", warmup_ratio=0.01, logging_steps=1, logging_first_step=True, save_strategy="steps", save_steps=a.save_steps, save_total_limit=3, eval_strategy="steps", eval_steps=a.save_steps, bf16=bf16, fp16=bool(has_cuda and not bf16), gradient_checkpointing=has_cuda, gradient_checkpointing_kwargs={"use_reentrant": False}, optim="paged_adamw_8bit" if has_cuda else "adamw_torch", report_to="none", remove_unused_columns=False, dataloader_pin_memory=has_cuda)
    trainer = Trainer(model=model, args=args, train_dataset=train_ds, eval_dataset=eval_ds, data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False), callbacks=[StepProgressCallback()])
    print(f"Training {a.model_id}: {a.max_steps} steps; checkpoint interval {a.save_steps}.")
    trainer.train(resume_from_checkpoint=str(a.resume_from_checkpoint) if a.resume_from_checkpoint else None)
    final_dir = a.output_dir / "final-adapter"
    trainer.save_model(str(final_dir))
    tokenizer.save_pretrained(str(final_dir))
    meta = {"base_model":a.model_id,"artifact_type":"QLoRA adapter; requires matching base model","max_steps":a.max_steps,"block_size":block,"batch_size":a.batch_size,"gradient_accumulation":a.gradient_accumulation,"learning_rate":a.learning_rate,"lora_rank":a.lora_rank,"training_blocks":len(train_ds),"validation_blocks":len(eval_ds),"checkpoint_interval":a.save_steps}
    (a.output_dir/"nova-training-config.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    print(f"Saved final adapter and resumable checkpoints in {a.output_dir}")

if __name__ == "__main__":
    main()
