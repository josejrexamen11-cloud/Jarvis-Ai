import os
from typing import Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()
app = FastAPI(title="JARVIS AI", version="1.0.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-3-7-sonnet-latest")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
SYSTEM_PROMPT = (
    "You are JARVIS, a precise, capable and technically rigorous AI assistant. "
    "Be direct, distinguish facts from uncertainty, and never claim actions or tests "
    "you have not performed."
)


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=100)
    provider: str = "auto"
    system: Optional[str] = SYSTEM_PROMPT


def normalize(messages):
    result = [
        {"role": m.role, "content": m.content}
        for m in messages
        if m.role in ("user", "assistant") and m.content.strip()
    ]
    if not result or result[-1]["role"] != "user":
        raise HTTPException(400, "The final message must be from the user.")
    return result


async def anthropic(messages, system):
    if not ANTHROPIC_API_KEY:
        raise RuntimeError("Anthropic API key is not configured.")
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"},
            json={"model": CLAUDE_MODEL, "max_tokens": 2048, "system": system or "", "messages": messages},
        )
    if r.is_error:
        raise RuntimeError(f"Anthropic HTTP {r.status_code}: {r.text[:300]}")
    data = r.json()
    answer = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    return answer, f"Claude ({CLAUDE_MODEL})"


async def openai(messages, system):
    if not OPENAI_API_KEY:
        raise RuntimeError("OpenAI API key is not configured.")
    chat = ([{"role": "system", "content": system}] if system else []) + messages
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json={"model": OPENAI_MODEL, "messages": chat},
        )
    if r.is_error:
        raise RuntimeError(f"OpenAI HTTP {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]["content"], f"OpenAI ({OPENAI_MODEL})"


async def ollama(messages, system):
    chat = ([{"role": "system", "content": system}] if system else []) + messages
    async with httpx.AsyncClient(timeout=180) as client:
        r = await client.post(
            f"{OLLAMA_URL}/api/chat",
            json={"model": OLLAMA_MODEL, "messages": chat, "stream": False},
        )
    if r.is_error:
        raise RuntimeError(f"Ollama HTTP {r.status_code}: {r.text[:300]}")
    return r.json().get("message", {}).get("content", ""), f"Ollama ({OLLAMA_MODEL})"


PROVIDERS = {"anthropic": anthropic, "openai": openai, "ollama": ollama}


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.get("/api/health")
async def health():
    return {"ok": True, "service": "JARVIS AI"}


@app.get("/api/status")
async def status():
    return {"providers": {
        "anthropic": {"configured": bool(ANTHROPIC_API_KEY), "model": CLAUDE_MODEL},
        "openai": {"configured": bool(OPENAI_API_KEY), "model": OPENAI_MODEL},
        "ollama": {"configured": True, "model": OLLAMA_MODEL, "url": OLLAMA_URL},
    }}


@app.post("/api/chat")
async def chat(req: ChatRequest):
    messages = normalize(req.messages)
    if req.provider not in ("auto", *PROVIDERS):
        raise HTTPException(400, "Provider must be auto, anthropic, openai, or ollama.")
    order = ["anthropic", "openai", "ollama"] if req.provider == "auto" else [req.provider]
    failures = []
    for name in order:
        try:
            answer, model = await PROVIDERS[name](messages, req.system)
            return {"reply": answer, "provider": name, "model": model, "fallbacks": failures}
        except Exception as exc:
            failures.append({"provider": name, "error": str(exc)[:300]})
    raise HTTPException(503, detail={"message": "No provider completed the request.", "failures": failures})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host=os.getenv("HOST", "127.0.0.1"),
                port=int(os.getenv("PORT", "8000")), reload=True)
