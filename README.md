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

Use Python 3.11+. Install requirements.txt, then run the dashboard:
uvicorn app.main:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000. The dashboard runs without an account. Hosted chat and image previews still need an inference provider; the training workflow below does not require an account or token.

Optional settings are listed in .env.example. HF_PROVIDER and HF_IMAGE_PROVIDER default to auto. Hugging Face provider availability, quotas, and prices vary; check account/provider terms before using routes that may be billable.

## Cloudflare test

1. Open Actions → NOVA Cloud Test → Run workflow.
2. Choose 5–240 minutes.
3. Open the run Summary for the temporary HTTPS URL and generated access code. The dashboard itself does not require an inference token; hosted chat/image previews remain unavailable until a provider is configured.

The workflow starts the web server and waits for health before starting cloudflared. Cancel the workflow to stop early. The URL and access code are visible to people who can view that Actions run. Anyone with both can use the test session; do not enter private data. The URL expires when the workflow stops. Quick Tunnels are for development, not permanent hosting.

## NOVA-Lite training from scratch

Install requirements-training.txt. Place licensed, approved UTF-8 .txt files under training/data/, then run:
python training/nova_lite/train.py --data-dir training/data --output-dir artifacts/nova-lite --steps 500

The decoder-only model uses 6 blocks, width 640, 10 attention heads, and a 1,024-token context; expected size is about 30.36M parameters. Byte-level UTF-8 tokenization can represent Albanian and other languages, but quality depends on curated data. The script refuses to start without text files.

This is a baseline trainer, not proof that a useful model has already been trained. Free Kaggle/Colab GPU availability and quotas vary. Standard GitHub-hosted runners are used here for web preview/CI, not as substitutes for large-model GPU training.

Keep API keys in secrets/environment variables. Do not commit weights, private data, or license-incompatible datasets. Record dataset provenance, licensing, languages, and version. An adapter alone is not a standalone model; identify its base-model dependency.

References:
- https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/
- https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct
- https://huggingface.co/HuggingFaceTB/SmolLM3-3B
- https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- https://huggingface.co/black-forest-labs/FLUX.1-schnell

## Train the entire NOVA family in one workflow

Open **Actions → NOVA Full Model Training → Run workflow**. One dispatch creates four independent jobs that run in parallel:

| Job | Training approach | Default work |
|---|---|---:|
| NOVA-Lite-1 | From-scratch 30M decoder-only model, CPU runner | 100 steps |
| NOVA-Thinking-1 | SmolLM3-3B QLoRA adapter | 3,000 steps |
| NOVA-Pro-1 | Qwen2.5-7B-Instruct QLoRA adapter | 6,000 steps |
| NOVA-Image-1-Lite-1B | Stable Diffusion 1.5-class LoRA adapter | 2,000 steps |

The Lite checkpoint is a standalone model. Thinking and Pro outputs are LoRA adapters and require their named base models. The initial Image output is also an adapter, not a standalone 1B model.

### Data required before training

- Lite: add licensed UTF-8 text files under `training/data/`.
- Thinking: add reasoning, maths, logic and code text under `training/thinking_data/`.
- Pro: add multilingual instruction, conversation, coding and knowledge text under `training/pro_data/`.
- Image: add licensed images and `metadata.jsonl` under `training/image_data/`.

No private, scraped, or license-incompatible data. Record source, license, language and version. The workflow intentionally fails a model job if its data is missing; other model jobs remain independent.

### Free GPU runner requirement

Lite uses a standard GitHub-hosted CPU runner. Thinking, Pro and Image require a CUDA GPU runner registered with these labels: `self-hosted`, `linux`, `x64`, `gpu`. GitHub-hosted standard runners do not provide a GPU. Connect an eligible free external GPU session as that runner before launching those three jobs; otherwise they remain queued. A suitable GPU and enough VRAM are still required (especially for Pro).

The training jobs do not use `HF_TOKEN` or any account secret. They download publicly accessible base-model files anonymously. If a model host makes a selected model private or gated, that job will stop with a clear download error; choose a public model instead. Check model and dataset licenses before training or redistributing outputs.

### Saving and resuming

Each job saves periodic checkpoints and uploads its final weights/adapter, configuration and training state as a GitHub Actions artifact for 30 days, including when a job fails after producing files. To continue a previous run, enter that run's ID in `resume_run_id`; each job restores its own artifact. Cancelled jobs can only upload files if the runner reaches the always-run upload step. Download artifacts promptly; they expire after 30 days.

## NOVA Android app (APK)

The Android client is a lightweight native Android application that opens the NOVA web studio in a secure WebView. It keeps the existing FastAPI/web application as the backend, so model inference and image generation continue to run on the configured NOVA server rather than being bundled into the APK.

### Build the APK

1. Open **Actions → Build NOVA Android APK → Run workflow** (or let a push affecting `android/**` build it automatically).
2. Optionally provide an HTTPS `server_url` to preconfigure the app. Leave it blank to enter the NOVA Cloud Test URL the first time the app opens.
3. Download the **NOVA-AI-Android-APK** artifact from the completed run. It contains `NOVA-AI.apk` and its SHA-256 checksum.

The package ID is `com.luisapps.nova`; minimum Android version is Android 6.0 (API 23). The app remembers the server URL on the device. Use an HTTPS NOVA server URL; temporary Cloudflare Quick Tunnel URLs expire when their workflow session ends.

### Install and test in the Android 14 emulator

Open **Actions → Launch Android 14 Browser Emulator → Run workflow** and paste a direct HTTPS download URL for `NOVA-AI.apk` into `apk_download_url`. The workflow reuses the Android 14 API 34 emulator, display, VNC and Cloudflare browser session, then downloads the APK, verifies it is a valid Android package, installs it using `adb install -r`, and launches its activity. Leave `apk_download_url` blank to use the emulator as before without installing an app.

The emulator's existing RAM, CPU, resolution, graphics and session-duration options remain available. Its browser/VNC URL is still public to anyone who has it; do not enter private data.
