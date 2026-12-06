from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F
from safetensors.torch import save_file

VOCAB = 259
BOS, EOS, PAD = 256, 257, 258


class Attention(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        if width % heads:
            raise ValueError("width must be divisible by heads")
        self.heads, self.head_dim, self.dropout = heads, width // heads, dropout
        self.qkv = nn.Linear(width, width * 3)
        self.proj = nn.Linear(width, width)

    def forward(self, x):
        batch, length, width = x.shape
        qkv = self.qkv(x).view(batch, length, 3, self.heads, self.head_dim)
        q, k, v = qkv.permute(2, 0, 3, 1, 4).unbind(0)
        y = F.scaled_dot_product_attention(
            q, k, v, is_causal=True,
            dropout_p=self.dropout if self.training else 0.0,
        )
        return self.proj(y.transpose(1, 2).contiguous().view(batch, length, width))


class Block(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        self.norm1 = nn.LayerNorm(width)
        self.attention = Attention(width, heads, dropout)
        self.norm2 = nn.LayerNorm(width)
        self.ff = nn.Sequential(
            nn.Linear(width, width * 4), nn.GELU(),
            nn.Linear(width * 4, width), nn.Dropout(dropout),
        )

    def forward(self, x):
        x = x + self.attention(self.norm1(x))
        return x + self.ff(self.norm2(x))


class NOVALite(nn.Module):
    def __init__(self, width=640, layers=6, heads=10, context=1024, dropout=0.1):
        super().__init__()
        self.context = context
        self.tokens = nn.Embedding(VOCAB, width)
        self.positions = nn.Embedding(context, width)
        self.blocks = nn.ModuleList([Block(width, heads, dropout) for _ in range(layers)])
        self.norm = nn.LayerNorm(width)
        self.lm_head = nn.Linear(width, VOCAB, bias=False)
        self.lm_head.weight = self.tokens.weight

    def forward(self, ids, targets=None):
        _, length = ids.shape
        if length > self.context:
            raise ValueError("Sequence exceeds context length.")
        pos = torch.arange(length, device=ids.device)
        x = self.tokens(ids) + self.positions(pos)[None, :, :]
        for block in self.blocks:
            x = block(x)
        logits = self.lm_head(self.norm(x))
        loss = None if targets is None else F.cross_entropy(logits.reshape(-1, VOCAB), targets.reshape(-1))
        return logits, loss


def parameter_count(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def load_tokens(directory):
    files = sorted(directory.rglob("*.txt"))
    if not files:
        raise SystemExit(f"No .txt files found under {directory}. Add approved UTF-8 text first.")
    # Use integer tokens, not bytearray: EOS/BOS IDs (256/257) exceed byte range.
    raw = []
    for path in files:
        text = path.read_bytes()
        if text.strip():
            raw.extend(text)
            raw.extend((EOS, BOS))
    if len(raw) < 2048:
        raise SystemExit(f"Dataset too small: found {len(raw)} tokens; add at least 2,048 bytes of approved text.")
    return torch.tensor(raw, dtype=torch.long)


def batch(data, size, length, device):
    if data.numel() <= length + 1:
        raise ValueError("Not enough tokens for this sequence length.")
    starts = torch.randint(data.numel() - length - 1, (size,))
    offsets = torch.arange(length)
    x = data[starts[:, None] + offsets]
    y = data[starts[:, None] + offsets + 1]
    return x.to(device), y.to(device)


@torch.no_grad()
def validate(model, train, val, args, device):
    model.eval()
    result = {}
    for name, data in (("train", train), ("validation", val)):
        losses = []
        for _ in range(args.eval_batches):
            x, y = batch(data, args.batch_size, args.sequence_length, device)
            _, loss = model(x, y)
            losses.append(loss.item())
        result[name] = sum(losses) / len(losses)
    model.train()
    return result


def main():
    parser = argparse.ArgumentParser(description="Train NOVA-Lite-1 from random initialization.")
    parser.add_argument("--data-dir", type=Path, default=Path("training/data"))
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/nova-lite"))
    parser.add_argument("--steps", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--sequence-length", type=int, default=256)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--grad-accumulation", type=int, default=4)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--save-interval", type=int, default=25)
    parser.add_argument("--resume-checkpoint", type=Path, default=None)
    args = parser.parse_args()
    if args.steps < 1 or args.batch_size < 1 or args.sequence_length < 8:
        raise SystemExit("Invalid steps, batch size, or sequence length.")
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training device: {device}")
    tokens = load_tokens(args.data_dir)
    split = min(max(args.sequence_length + 2, int(tokens.numel() * .98)), tokens.numel() - args.sequence_length - 2)
    train, val = tokens[:split], tokens[split:]
    model = NOVALite().to(device)
    params = parameter_count(model)
    print(f"NOVA-Lite parameters: {params:,} ({params / 1_000_000:.2f}M)")
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=.1)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    started, best, metrics = time.time(), math.inf, []
    start_step = 1
    if args.resume_checkpoint:
        state = torch.load(args.resume_checkpoint, map_location=device, weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        start_step = int(state["step"]) + 1
        best = float(state.get("best_validation", best))
        metrics = state.get("metrics", [])
        print(f"Resuming from step {start_step - 1}")

    for step in range(start_step, args.steps + 1):
        optimizer.zero_grad(set_to_none=True)
        total = 0.0
        for _ in range(args.grad_accumulation):
            x, y = batch(train, args.batch_size, args.sequence_length, device)
            _, loss = model(x, y)
            (loss / args.grad_accumulation).backward()
            total += loss.detach().item()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        print(f"Trained step {step}/{args.steps} | batch_loss={total / args.grad_accumulation:.4f}", flush=True)
        if step == 1 or step % args.eval_interval == 0 or step == args.steps:
            score = validate(model, train, val, args, device)
            score.update({"step": step, "batch_loss": total / args.grad_accumulation})
            metrics.append(score)
            best = min(best, score["validation"])
            print(f"step {step}/{args.steps} train={score['train']:.4f} val={score['validation']:.4f}")
        if step % args.save_interval == 0 or step == args.steps:
            checkpoint_path = args.output_dir / "latest-training.pt"
            torch.save({"step": step, "model": model.state_dict(), "optimizer": optimizer.state_dict(), "best_validation": best, "metrics": metrics, "rng_state": torch.get_rng_state()}, checkpoint_path)
            print(f"Training checkpoint saved: {checkpoint_path}")

    weights = args.output_dir / "nova-lite-1-30m.safetensors"
    save_file({k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}, str(weights))
    config = {
        "model_name": "NOVA-Lite-1", "architecture": "decoder-only transformer",
        "initialization": "random", "target_parameters": 30_000_000, "actual_parameters": params,
        "vocab_size": VOCAB, "tokenization": "UTF-8 byte tokens with BOS/EOS/PAD IDs",
        "layers": 6, "hidden_size": 640, "attention_heads": 10,
        "max_sequence_length": 1024, "training_sequence_length": args.sequence_length,
        "optimizer": "AdamW", "learning_rate": args.learning_rate, "steps": args.steps,
        "batch_size": args.batch_size, "gradient_accumulation": args.grad_accumulation,
        "device": str(device), "training_seconds": round(time.time() - started, 2),
        "best_validation_loss": best, "weights_file": weights.name,
    }
    (args.output_dir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    (args.output_dir / "training_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Standalone checkpoint saved to {weights}. Evaluate it before release.")


if __name__ == "__main__":
    main()
