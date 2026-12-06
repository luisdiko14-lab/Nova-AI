from __future__ import annotations

import asyncio
import hmac
import io
import logging
import os
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from huggingface_hub import InferenceClient

from app.runtime import generate_text, generate_trained_image, model_diagnostics, trained_model_status
from pydantic import BaseModel, Field

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("nova")
STATIC = Path(__file__).resolve().parent / "static"

TEXT_MODELS = {
    "nova-lite-1": {
        "id": "nova-lite-1", "name": "NOVA-Lite-1", "target": "30M",
        "preview_size": "135M",
        "preview_model": os.getenv("NOVA_LITE_PREVIEW_MODEL", "HuggingFaceTB/SmolLM2-135M-Instruct"),
        "kind": "Compact", "runtime_key": "lite",
    },
    "nova-thinking-1": {
        "id": "nova-thinking-1", "name": "NOVA-Thinking-1", "target": "3B",
        "preview_size": "3B",
        "preview_model": os.getenv("NOVA_THINKING_PREVIEW_MODEL", "HuggingFaceTB/SmolLM3-3B"),
        "kind": "Reasoning", "runtime_key": "thinking",
    },
    "nova-pro-1": {
        "id": "nova-pro-1", "name": "NOVA-Pro-1", "target": "7B class",
        "preview_size": "7.61B",
        "preview_model": os.getenv("NOVA_PRO_PREVIEW_MODEL", "Qwen/Qwen2.5-7B-Instruct"),
        "kind": "General", "runtime_key": "pro",
    },
}
IMAGE_MODEL = {
    "id": "nova-image-1-lite-1b", "name": "NOVA-Image-1-Lite-1B", "target": "1B",
    "preview_size": "12B",
    "preview_model": os.getenv("NOVA_IMAGE_PREVIEW_MODEL", "black-forest-labs/FLUX.1-schnell"),
    "kind": "Image", "runtime_key": "image",
}


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatBody(BaseModel):
    model: str
    messages: list[Message] = Field(min_length=1, max_length=24)
    max_new_tokens: int = Field(default=512, ge=32, le=1024)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)


class ImageBody(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)


def check_access(code: str | None = Header(default=None, alias="X-NOVA-Access")):
    expected = os.getenv("NOVA_ACCESS_PASSWORD", "")
    if expected and not hmac.compare_digest(code or "", expected):
        raise HTTPException(401, "A valid NOVA test access code is required.")


def token_or_error() -> str:
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if not token:
        raise HTTPException(
            503,
            "Hosted inference is not configured. Add HF_TOKEN as a server environment variable or GitHub Actions secret. Dashboard works without it.",
        )
    return token


def describe(model: dict, configured: bool) -> dict:
    return {
        **model,
        "training_status": "Trained ZIP loaded" if (model.get("runtime_key") and trained_model_status(model["runtime_key"])) else "No trained ZIP loaded",
        "inference_status": "Local trained model" if (model.get("runtime_key") and trained_model_status(model["runtime_key"])) else ("Preview backend configured" if configured else "HF_TOKEN required"),
        "is_nova_checkpoint": bool(model.get("runtime_key") and trained_model_status(model["runtime_key"])),
    }


app = FastAPI(title="NOVA AI", description="NOVA model family web studio", version="0.1.0")
app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "access_required": bool(os.getenv("NOVA_ACCESS_PASSWORD")),
        "hf_token_configured": bool(os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")),
    }


@app.get("/api/diagnostics", dependencies=[Depends(check_access)])
async def diagnostics():
    token_configured = bool(os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN"))
    lite = model_diagnostics("lite")
    warnings = list(lite["warnings"])
    if not token_configured and not lite["loaded"]:
        warnings.append("HF_TOKEN is not configured, so Lite cannot fall back to hosted preview if its checkpoint fails.")
    return {
        "status": "warning" if warnings else "ok",
        "lite": lite,
        "hosted_fallback_configured": token_configured,
        "warnings": warnings,
    }


@app.get("/api/models", dependencies=[Depends(check_access)])
async def models():
    configured = bool(os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN"))
    return {
        "models": [describe(item, configured) for item in TEXT_MODELS.values()],
        "image_model": describe(IMAGE_MODEL, configured),
        "notice": "A loaded trained ZIP is used locally. Otherwise, the configured hosted preview is used.",
    }


@app.post("/api/chat", dependencies=[Depends(check_access)])
async def chat(body: ChatBody):
    model = TEXT_MODELS.get(body.model)
    if model is None:
        raise HTTPException(400, "Unknown NOVA text model.")
    try:
        trained_answer = await asyncio.to_thread(generate_text, model["runtime_key"], [m.model_dump() for m in body.messages], body.max_new_tokens, body.temperature)
    except Exception:
        logger.exception("NOVA_%s_INFERENCE_FAILED; trying hosted fallback", model["runtime_key"].upper())
        trained_answer = None
    if trained_answer:
        return {"model": body.model, "is_nova_checkpoint": True, "answer": trained_answer}
    logger.warning("NOVA_%s_HOSTED_FALLBACK: trained checkpoint unavailable; using preview backend", model["runtime_key"].upper())
    token = token_or_error()
    messages = [{
        "role": "system",
        "content": (
            "You are a temporary hosted preview backend in NOVA AI. Never claim that you are a trained NOVA checkpoint. "
            "Reply helpfully and support Albanian or English when the user uses either language."
        ),
    }]
    messages.extend(message.model_dump() for message in body.messages)

    def infer():
        client = InferenceClient(provider=os.getenv("HF_PROVIDER", "auto"), api_key=token)
        result = client.chat_completion(
            model=model["preview_model"],
            messages=messages,
            max_tokens=body.max_new_tokens,
            temperature=body.temperature,
        )
        answer = result.choices[0].message.content
        return answer.strip() if isinstance(answer, str) else str(answer or "")

    try:
        answer = await asyncio.to_thread(infer)
    except Exception as exc:
        logger.exception("Chat preview failed for %s", body.model)
        raise HTTPException(
            502,
            f"Preview provider failed ({type(exc).__name__}). Check token permissions, provider, and model availability.",
        ) from exc
    if not answer:
        raise HTTPException(502, "The inference provider returned an empty response.")
    return {
        "model": body.model,
        "preview_model": model["preview_model"],
        "is_nova_checkpoint": False,
        "answer": answer,
    }


@app.post("/api/image", dependencies=[Depends(check_access)])
async def image(body: ImageBody):
    trained_image = await asyncio.to_thread(generate_trained_image, body.prompt)
    if trained_image is not None:
        output = io.BytesIO()
        trained_image.save(output, format="PNG")
        return Response(output.getvalue(), media_type="image/png", headers={"X-NOVA-Model": IMAGE_MODEL["id"], "X-NOVA-Trained": "true", "Cache-Control": "no-store"})
    token = token_or_error()

    def generate():
        client = InferenceClient(provider=os.getenv("HF_IMAGE_PROVIDER", "auto"), api_key=token)
        result = client.text_to_image(prompt=body.prompt, model=IMAGE_MODEL["preview_model"])
        output = io.BytesIO()
        result.save(output, format="PNG")
        return output.getvalue()

    try:
        data = await asyncio.to_thread(generate)
    except Exception as exc:
        logger.exception("Image preview failed")
        raise HTTPException(
            502,
            f"Image preview provider failed ({type(exc).__name__}). Check provider and model availability.",
        ) from exc
    return Response(
        data, media_type="image/png",
        headers={"X-NOVA-Model": IMAGE_MODEL["id"], "Cache-Control": "no-store"},
    )
