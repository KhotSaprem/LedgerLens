"""Optional, explicit aggregate-only Gemini narrative. Never called by the ETL."""

import os
import re
import httpx
import redis
from .analytics import analyze


def enabled():
    return bool(
        os.getenv("GEMINI_API_KEY")
        and re.fullmatch(r"[a-zA-Z0-9.-]+", os.getenv("GEMINI_MODEL", ""))
    )


def summarize(db, workspace, currency, start, end):
    data = analyze(db, workspace, currency, start, end)
    aggregate = {key: data[key] for key in ("income", "expenses", "net", "volume")}
    fallback = f"{currency} revenue {data['income']}, expenses {data['expenses']}, net cash flow {data['net']}. {len(data['findings'])} rule findings."
    if not enabled():
        return {"source": "rules", "summary": fallback}
    try:
        broker = redis.Redis.from_url(
            os.environ["BROKER_URL"], socket_connect_timeout=2, socket_timeout=2
        )
        if not broker.set("ledgerlens:narrative:" + workspace, "1", nx=True, ex=60):
            return {"source": "rules", "summary": fallback}
        model = os.environ["GEMINI_MODEL"]
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json={
                "contents": [
                    {
                        "parts": [
                            {
                                "text": f"Summarize these {currency} totals in two sentences. Use only supplied facts. {aggregate}"
                            }
                        ]
                    }
                ],
                "generationConfig": {"maxOutputTokens": 180},
            },
            timeout=6,
        )
        response.raise_for_status()
        message = response.json()["candidates"][0]["content"]["parts"][0][
            "text"
        ].strip()
        if message:
            return {"source": "Gemini", "summary": message[:1500]}
    except (
        httpx.HTTPError,
        redis.RedisError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        AttributeError,
    ):
        pass
    return {"source": "rules", "summary": fallback}
