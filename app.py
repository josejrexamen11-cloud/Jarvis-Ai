import os
from typing import Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()
app = FastAPI(title="JARVIS AI", version="1.1.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-6")
GPT_MODEL = os.getenv("GPT_MODEL", "gpt-6.2-sol")
SYSTEM_PROMPT = (
    "You are JARVIS, a precise, capable and technically rigorous AI assistant. "
    "Be direct, distinguish facts from uncertainty, and never claim actions or tests "
    "you have not performed."
)


class Message(BaseModel):
    role: str
    content: str = Field(max_length=100000)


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
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": CLAUDE_MODEL,
                "max_tokens": 4096,
                "system": system or "",
                "messages": messages,
            },
        )
    if r.is_error:
        raise RuntimeError(f"Anthropic HTTP {r.status_code}: {r.text[:500]}")
    data = r.json()
    answer = "".join(
        block.get("text", "")
        for block in data.get("content", [])
        if block.get("type") == "text"
    )
    if not answer:
        raise RuntimeError("Claude returned an empty response.")
    return answer, f"Claude · {CLAUDE_MODEL}"


async def openai(messages, system):
    if not OPENAI_API_KEY:
        raise RuntimeError("OpenAI API key is not configured.")
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": GPT_MODEL,
                "instructions": system or "",
                "input": messages,
                "max_output_tokens": 4096,
            },
        )
    if r.is_error:
        raise RuntimeError(f"OpenAI HTTP {r.status_code}: {r.text[:500]}")
    data = r.json()
    answer = data.get("output_text", "")
    if not answer:
        chunks = []
        for item in data.get("output", []):
            if item.get("type") == "message":
                chunks.extend(
                    part.get("text", "")
                    for part in item.get("content", [])
                    if part.get("type") == "output_text"
                )
        answer = "".join(chunks)
    if not answer:
        raise RuntimeError("GPT returned an empty response.")
    return answer, f"GPT · {GPT_MODEL}"


PROVIDERS = {"claude": anthropic, "gpt": openai}


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.get("/api/health")
async def health():
    return {"ok": True, "service": "JARVIS AI", "providers": ["claude", "gpt"]}


@app.get("/api/status")
async def status():
    return {
        "providers": {
            "claude": {"configured": bool(ANTHROPIC_API_KEY), "model": CLAUDE_MODEL},
            "gpt": {"configured": bool(OPENAI_API_KEY), "model": GPT_MODEL},
        }
    }


@app.post("/api/chat")
async def chat(req: ChatRequest):
    messages = normalize(req.messages)
    if req.provider not in ("auto", "claude", "gpt"):
        raise HTTPException(400, "Provider must be auto, claude, or gpt.")
    order = ["claude", "gpt"] if req.provider == "auto" else [req.provider]
    failures = []
    for name in order:
        try:
            answer, model = await PROVIDERS[name](messages, req.system)
            return {
                "reply": answer,
                "provider": name,
                "model": model,
                "fallbacks": failures,
            }
        except (httpx.HTTPError, RuntimeError, ValueError, KeyError) as exc:
            failures.append({"provider": name, "error": str(exc)[:500]})
    raise HTTPException(
        503,
        detail={"message": "No provider completed the request.", "failures": failures},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )
