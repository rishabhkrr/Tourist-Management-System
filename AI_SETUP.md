# Wanderly AI / SLM setup

Wanderly now includes a customer-facing travel assistant, persistent chat sessions, catalogue-grounded package recommendations, an admin AI workspace, and a lightweight content-based recommender.

## Default SLM connector

The backend is provider-agnostic and uses an OpenAI-compatible chat-completions endpoint. The default model is **Qwen/Qwen3.5-4B** (4B-parameter open-weight model, Apache-2.0). The web service does not download or host model weights; inference runs with the selected hosted provider or your own OpenAI-compatible endpoint.

Set these variables on Render → Service → Environment:

| Variable | Default | Purpose |
|---|---|---|
| `AI_PROVIDER` | `openai_compatible` | Provider adapter |
| `AI_BASE_URL` | `https://router.huggingface.co/v1` | OpenAI-compatible endpoint base URL |
| `AI_MODEL` | `Qwen/Qwen3.5-4B` | Model identifier |
| `AI_API_KEY` | — | Provider access token (or use `HF_TOKEN`) |

The service expects the endpoint to implement `POST /chat/completions`. For Hugging Face Inference Providers, create a user access token and verify the selected model is currently served by an enabled provider on your account. Model/provider availability and usage charges are controlled by that provider. You can alternatively point `AI_BASE_URL`, `AI_MODEL`, and `AI_API_KEY` at a dedicated vLLM, SGLang, or other OpenAI-compatible endpoint.

### Optional Gemini adapter

For a managed low-latency alternative (not an open-weight SLM), configure:

- `AI_PROVIDER=gemini`
- `AI_MODEL=gemini-3.5-flash-lite`
- `GEMINI_API_KEY=<your key>`

Only provider keys belong in server environment variables. Never put them in React, a public repository, or browser local storage.

## Included AI / ML features

- Guest and signed-in chat, with per-account conversation histories.
- Booking-aware answers for the authenticated traveller only.
- Package discovery grounded in the active catalogue, with package cards linking to the actual detail / booking-request page.
- Itinerary drafting and booking/support guidance; the assistant cannot claim a booking is confirmed or alter records.
- Per-answer helpful / not-helpful feedback and clear-conversation action.
- TF-IDF content-based package matching with budget/category preferences.
- Admin AI dashboard with model connection diagnostics, booking demand trend projection, cancellation metrics, popular packages, assistant usage and a recommendation test console.

## Persistence and production notes

The assistant tables are created automatically by SQLAlchemy on startup. The current hosted preview uses the service's SQLite default, which is not durable across all Render instance replacements. For lasting chat histories, booking analytics and customer data, connect a persistent PostgreSQL database and set `DATABASE_URL` before production use. The existing free preview database is time-limited; use a production database plan for real customer records.

Forecasts are statistical projections from the available booking history, not guarantees. Their confidence is labelled low when there is little history. Package matching ranks descriptions and stated preferences; it does not verify live inventory or confirm availability.
