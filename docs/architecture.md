# NOVA AI architecture

## Web application

The frontend is a static HTML/CSS/JavaScript app served by FastAPI. The backend exposes health, model-catalog, chat, and image-generation endpoints. Hugging Face credentials stay on the server.

## Model routing

The three chat choices and one image choice are catalog entries with independently configurable preview backends. Preview IDs do not represent NOVA model checkpoints. The web UI and API return that distinction explicitly.

## Training direction

NOVA-Lite is the first model planned to train from random initialization. The included baseline uses a byte-level UTF-8 tokenizer and decoder-only Transformer. Its target is approximately 30M parameters. Training data is not bundled; only approved, licensed data should be added.

Thinking, Pro, and Image each need their own reviewed architecture/base-model and training plan. Large-model fine-tuning requires a suitable free external GPU session; GitHub-hosted runners coordinate jobs and run CI but are not the training GPU.

## Temporary testing

The manually dispatched Cloudflare workflow starts the API server, checks its health, and only then opens a Quick Tunnel. A generated access code protects API operations. The tunnel is temporary and should not be used for private or production workloads.
