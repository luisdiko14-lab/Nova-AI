# NOVA Image training data

Place approved images here and add `metadata.jsonl` with one object per image:

```jsonl
{"file_name":"sample-001.png","text":"A red bicycle leaning against a brick wall"}
{"file_name":"sample-002.jpg","text":"A mountain lake at sunrise"}
```

Use images you own or have explicit permission to train on. The initial workflow fine-tunes a Stable Diffusion 1.5-class base using LoRA. The output is an adapter, not a standalone 1B checkpoint, and requires the matching base model.
