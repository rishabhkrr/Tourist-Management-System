"""Wanderly's locally trained SLM and ML recommendation helpers.

The SLM runtime only loads weights produced by slm/train.py from random
initialization. No external pretrained model or hosted LLM API is used.
"""
from __future__ import annotations

import json
import math
import os
import re
import json
import urllib.error
import urllib.request
from collections import Counter
from typing import Any


TOKEN_RE = re.compile(r"[a-z0-9]{2,}", re.I)


def _remote_slm_settings():
    url = os.getenv("WANDERLY_SLM_URL", "").strip().rstrip("/")
    token = os.getenv("WANDERLY_SLM_INTERNAL_TOKEN", "").strip()
    return url, token


def model_config() -> dict[str, Any]:
    url, token = _remote_slm_settings()
    if url and token:
        request = urllib.request.Request(url + "/health", headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                status = json.loads(response.read().decode("utf-8"))
                status["provider"] = "self_hosted"
                status["model"] = status.get("model", "Wanderly-SLM-v1")
                return status
        except Exception as exc:
            return {
                "provider": "self_hosted", "model": "Wanderly-SLM-v1", "configured": False,
                "checkpoint_present": False, "tokenizer_present": False,
                "weights_origin": "random_initialization",
                "reason": f"Private SLM inference service is unreachable: {str(exc)[:180]}",
            }
    try:
        from slm.runtime import model_status
        return model_status()
    except Exception:
        return {
            "provider": "self_hosted",
            "model": "Wanderly-SLM-v1",
            "configured": False,
            "checkpoint_present": False,
            "tokenizer_present": False,
            "weights_origin": "random_initialization",
            "reason": "The trained checkpoint or PyTorch inference runtime is not installed.",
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


def generate_reply(system_prompt: str, history: list[dict[str, str]]) -> str:
    """Generate only with our own checkpoint, locally or via our private inference service."""
    url, token = _remote_slm_settings()
    if url and token:
        payload = json.dumps({"system_prompt": system_prompt, "history": history[-12:], "max_new_tokens": 120}).encode("utf-8")
        request = urllib.request.Request(
            url + "/generate", data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
            reply = str(result.get("reply", "")).strip()
            if not reply:
                raise RuntimeError("Wanderly SLM returned an empty response.")
            return reply[:3000]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"Wanderly's private SLM service returned HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError("Wanderly's private SLM inference service is unreachable.") from exc
    config = model_config()
    if not config.get("configured"):
        raise RuntimeError("WANDERLY_SLM_NOT_TRAINED")
    from slm.runtime import generate_chat
    return generate_chat(system_prompt, history)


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
            "Wanderly's own SLM has not been trained and installed yet, so I’m using the live catalogue matcher for now."
        )
    if any(x in lowered for x in ("hello", "hi", "hey", "namaste")):
        return "Hello! I’m Wanderly’s travel assistant. Tell me your destination, dates, budget, group size or the kind of trip you enjoy, and I’ll help narrow it down."
    return (
        "I can help discover available packages, compare destinations and prices, suggest an itinerary, "
        "explain the booking process, and point you to support. Tell me your budget, travel dates or preferred travel style. "
        "Wanderly's own SLM checkpoint is not trained and installed yet, so detailed generative answers are currently limited."
    )
