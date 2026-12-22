"""Wanderly's small-language-model and retrieval/recommendation helpers.

The web service never loads model weights. It calls an OpenAI-compatible hosted
inference endpoint (default: Hugging Face router + Qwen3.5-4B) so the Render
web process stays lightweight. Provider secrets are read only from environment.
"""
from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from collections import Counter
from typing import Any


TOKEN_RE = re.compile(r"[a-z0-9]{2,}", re.I)


def model_config() -> dict[str, Any]:
    provider = os.getenv("AI_PROVIDER", "openai_compatible").strip().lower()
    model = os.getenv("AI_MODEL", "Qwen/Qwen3.5-4B").strip()
    base_url = os.getenv("AI_BASE_URL", "https://router.huggingface.co/v1").strip().rstrip("/")
    api_key = os.getenv("AI_API_KEY") or os.getenv("HF_TOKEN") or os.getenv("GEMINI_API_KEY")
    return {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "configured": bool(api_key and (provider == "gemini" or base_url)),
        "api_key": api_key,
    }


def _tokens(text: str) -> list[str]:
    return [x.lower() for x in TOKEN_RE.findall(text or "")]


def recommend_packages(packages: list[Any], query: str, budget_min: float | None = None,
                       budget_max: float | None = None, category: str | None = None,
                       limit: int = 4) -> list[dict[str, Any]]:
    """Content-based TF-IDF ranking over live package text + preference filters."""
    active = [p for p in packages if getattr(p, "is_active", True)]
    if not active:
        return []
    query_tokens = _tokens(query)
    docs = []
    for p in active:
        text = " ".join([
            getattr(p, "name", ""), getattr(p, "location", ""),
            getattr(p, "package_type", ""), getattr(p, "duration", ""),
            getattr(p, "features", ""), getattr(p, "details", ""),
        ])
        docs.append(_tokens(text))
    df = Counter(token for doc in docs for token in set(doc))
    n = len(docs)
    q_tf = Counter(query_tokens)
    q_vec = {t: (1 + math.log(count)) * (math.log((n + 1) / (df.get(t, 0) + 1)) + 1)
             for t, count in q_tf.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
    results = []
    for p, tokens in zip(active, docs):
        tf = Counter(tokens)
        vec = {t: (1 + math.log(count)) * (math.log((n + 1) / (df.get(t, 0) + 1)) + 1)
               for t, count in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        similarity = sum(q_vec.get(t, 0.0) * v for t, v in vec.items()) / (q_norm * norm)
        price = float(getattr(p, "price", 0) or 0)
        if category and category.lower() not in ("all", "any") and getattr(p, "package_type", "").lower() != category.lower():
            continue
        budget_penalty = 0.0
        if budget_max and price > budget_max:
            budget_penalty = min(0.35, (price - budget_max) / max(budget_max, 1) * 0.22)
        if budget_min and price < budget_min:
            budget_penalty += min(0.12, (budget_min - price) / max(budget_min, 1) * 0.08)
        rating = float(getattr(p, "rating", 4.5) or 4.5)
        score = max(0.0, similarity * 0.78 + (rating / 5.0) * 0.22 - budget_penalty)
        reasons = []
        if similarity > 0.03:
            shared = [t for t in query_tokens if t in set(tokens)]
            if shared:
                reasons.append("Matches " + ", ".join(dict.fromkeys(shared[:3])))
        if budget_max and price <= budget_max:
            reasons.append("Within your stated budget")
        if not reasons:
            reasons.append("Highly rated travel option")
        results.append({
            "id": p.id, "name": p.name, "location": p.location,
            "package_type": p.package_type, "duration": p.duration,
            "price": price, "rating": rating, "image_url": p.image_url,
            "features": p.features, "score": round(score, 4),
            "match_reason": " · ".join(reasons),
        })
    results.sort(key=lambda x: (x["score"], x["rating"]), reverse=True)
    return results[:max(1, min(limit, 8))]


def _strip_model_markup(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S | re.I)
    text = re.sub(r"<|[^|]{1,40}|>", "", text)
    return text.strip()


def generate_reply(system_prompt: str, history: list[dict[str, str]]) -> str:
    cfg = model_config()
    if not cfg["configured"]:
        raise RuntimeError("AI_MODEL_NOT_CONFIGURED")
    api_key = cfg["api_key"]
    if cfg["provider"] == "gemini":
        model = cfg["model"] or "gemini-3.5-flash-lite"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        contents = []
        for item in history:
            role = "model" if item["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": item["content"]}]})
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.35, "maxOutputTokens": 700},
        }
        headers = {"Content-Type": "application/json"}
    else:
        url = cfg["base_url"] + "/chat/completions"
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend({"role": item["role"], "content": item["content"]} for item in history)
        body = {
            "model": cfg["model"],
            "messages": messages,
            "temperature": 0.35,
            "max_tokens": 700,
        }
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=28) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        message = exc.read().decode("utf-8", errors="replace")[:600]
        raise RuntimeError(f"AI provider returned HTTP {exc.code}: {message}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError("AI provider could not be reached. Check the configured endpoint.") from exc
    if cfg["provider"] == "gemini":
        candidates = result.get("candidates") or []
        parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
        text = "\n".join(p.get("text", "") for p in parts)
    else:
        choices = result.get("choices") or []
        message = choices[0].get("message") or {} if choices else {}
        text = message.get("content") or ""
        if isinstance(text, list):
            text = "\n".join(x.get("text", "") for x in text if isinstance(x, dict))
    clean = _strip_model_markup(str(text))
    if not clean:
        raise RuntimeError("The AI model returned an empty response.")
    return clean[:5000]


def fallback_reply(message: str, recommendations: list[dict[str, Any]], bookings: list[dict[str, Any]]) -> str:
    lowered = message.lower()
    if any(x in lowered for x in ("booking status", "my booking", "my trip", "reservation")) and bookings:
        lines = [f"Your latest booking is **{bookings[0]['package_name']}** — status: **{bookings[0]['status']}** ({bookings[0]['from_date']} to {bookings[0]['to_date']})."]
        if len(bookings) > 1:
            lines.append(f"You have {len(bookings)} booking records in your account.")
        return " ".join(lines) + " I can also help you explore another trip."
    if recommendations:
        names = ", ".join(x["name"] for x in recommendations[:3])
        return (
            f"Based on the destinations and preferences in your message, these are good places to start: {names}. "
            "Open any package card below to see details and send a booking request. "
            "The SLM connection is not active yet, so I’m using Wanderly’s live catalogue matcher for now."
        )
    if any(x in lowered for x in ("hello", "hi", "hey", "namaste")):
        return "Hello! I’m Wanderly’s travel assistant. Tell me your destination, dates, budget, group size or the kind of trip you enjoy, and I’ll help narrow it down."
    return (
        "I can help discover available packages, compare destinations and prices, suggest an itinerary, "
        "explain the booking process, and point you to support. Tell me your budget, travel dates or preferred travel style. "
        "The hosted SLM key has not been added yet, so detailed generative answers are currently limited."
    )
