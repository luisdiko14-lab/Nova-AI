# NOVA AI

A multilingual AI web studio with model switching, chat, image generation, and a manually dispatched Cloudflare Quick Tunnel preview.

## Model slots

| Model | NOVA target | Temporary hosted preview |
|---|---:|---|
| NOVA-Lite-1 | 30M | HuggingFaceTB/SmolLM2-135M-Instruct (135M) |
| NOVA-Thinking-1 | 3B | HuggingFaceTB/SmolLM3-3B |
| NOVA-Pro-1 | 7B class | Qwen/Qwen2.5-7B-Instruct (7.61B) |
| NOVA-Image-1-Lite-1B | 1B | black-forest-labs/FLUX.1-schnell (12B) |

**These are preview backends, not NOVA-trained checkpoints.** The app labels the difference. In particular, FLUX is a temporary 12B image preview, not the planned 1B NOVA image model.

## Local run

Use Python 3.11+. Install requirements.txt, set HF_TOKEN to a Hugging Face user token with Inference permissions, then run:
uvicorn app.main:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000. Without HF_TOKEN, the dashboard and model status work but hosted chat/image requests show a setup message. Never put the token in browser JavaScript.

Optional settings are listed in .env.example. HF_PROVIDER and HF_IMAGE_PROVIDER default to auto. Hugging Face provider availability, quotas, and prices vary; check account/provider terms before using routes that may be billable.

## Cloudflare test

1. Add HF_TOKEN under repository Settings → Secrets and variables → Actions (optional for dashboard-only testing).
2. Open Actions → NOVA Cloud Test → Run workflow.
3. Choose 5–240 minutes.
4. Open the run Summary for the temporary HTTPS URL and generated access code.

The workflow starts the web server and waits for health before starting cloudflared. Cancel the workflow to stop early. The URL and access code are visible to people who can view that Actions run. Anyone with both can use the test session; do not enter private data. The URL expires when the workflow stops. Quick Tunnels are for development, not permanent hosting.

## NOVA-Lite training from scratch

Install requirements-training.txt. Place licensed, approved UTF-8 .txt files under training/data/, then run:
python training/nova_lite/train.py --data-dir training/data --output-dir artifacts/nova-lite --steps 500

The decoder-only model uses 6 blocks, width 640, 10 attention heads, and a 1,024-token context; expected size is about 30.36M parameters. Byte-level UTF-8 tokenization can represent Albanian and other languages, but quality depends on curated data. The script refuses to start without text files.

This is a baseline trainer, not proof that a useful model has already been trained. Free Kaggle/Colab GPU availability and quotas vary. Standard GitHub-hosted runners are used here for web preview/CI, not as substitutes for large-model GPU training.

Keep API keys in secrets/environment variables. Do not commit weights, private data, or license-incompatible datasets. Record dataset provenance, licensing, languages, and version. An adapter alone is not a standalone model; identify its base-model dependency.

References:
- https://huggingface.co/docs/huggingface_hub/guides/inference
- https://huggingface.co/docs/inference-providers
- https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/
- https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct
- https://huggingface.co/HuggingFaceTB/SmolLM3-3B
- https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- https://huggingface.co/black-forest-labs/FLUX.1-schnell
