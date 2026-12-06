# NOVA-Lite-1

This model is trained from random initialization, not wrapped around an API. The baseline is a GPT-style decoder with 6 blocks, width 640, 10 attention heads, 1,024-token context, and byte-level UTF-8 tokenization. Its parameter count is approximately 30.36M.

The trainer refuses to start without curated text files. It still needs more robust data cleaning, checkpoint resume, a proper held-out test split, and multilingual benchmarks before any release candidate. See the root README for the command.
