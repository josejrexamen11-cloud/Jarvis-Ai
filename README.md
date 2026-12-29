# JARVIS AI

A two-provider AI chat app powered exclusively by Anthropic Claude and OpenAI GPT.

## Features
- Unified browser chat interface
- Claude and GPT providers
- Automatic fallback: Claude → GPT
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

Start with `python app.py`, then open http://127.0.0.1:8000.

## Usage and limits
Auto mode tries Claude, then GPT when a provider request fails. API usage is billed and rate-limited by each provider. This app does not bypass quotas or provide unlimited subscription usage.

## Security
The app binds to 127.0.0.1 by default. Do not expose it publicly without authentication, HTTPS, rate limiting, and deployment hardening. Chat messages are sent to the selected AI provider.
