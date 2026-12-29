# JARVIS AI

A multi-provider AI chat app with Claude, OpenAI, and local Ollama support.

## Features
- Unified browser chat interface
- Claude (Anthropic), OpenAI, and Ollama providers
- Automatic fallback: Claude → OpenAI → Ollama
- Manual provider selection
- API keys stored server-side in environment variables

## Run locally
Requires Python 3.10+. Create a virtual environment, then:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then add the API keys you own. Never commit `.env`.

For local inference, install Ollama and run `ollama pull qwen2.5:7b`.

Start with `python app.py`, then open http://127.0.0.1:8000.

## Usage and limits
Auto mode tries Claude, then OpenAI, then Ollama when a provider request fails. Cloud API usage is billed and rate-limited by each provider. Ollama runs locally and avoids cloud message quotas, subject to your hardware. This does not unlock or provide unlimited Claude subscription usage.

## Security
The app binds to 127.0.0.1 by default. Do not expose it publicly without authentication, HTTPS, rate limiting, and deployment hardening. Chat messages are sent to the selected AI provider.
