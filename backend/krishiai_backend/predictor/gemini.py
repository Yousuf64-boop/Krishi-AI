"""Authenticated streaming chat. Only text entered in Gemini mode leaves the app."""

import json
import os
import re
import time

import requests
from django.http import StreamingHttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from .workspace import authenticated, body, error

LANGUAGES = {"en-IN": "English", "bn-IN": "Bengali", "hi-IN": "Hindi"}
PROMPT = """You are KrishiBot, a farming education assistant for India. Use simple practical language.
Keep the answer under 180 words. Ask a short clarifying question when context is missing.
Never claim access to users' saved data, imagery, prices, weather, location or current news.
For farm records suggest switching to the Farm records tab. Do not invent citations or measurements.
Do not prescribe pesticides, doses or definitive diagnoses. Recommend an extension officer for treatment.
Reply in """


def endpoint():
    model = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,90}", model):
        raise ValueError("Invalid model ID")
    return "https://generativelanguage.googleapis.com/v1beta/models/" + model


def headers():
    return {"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()}


def line(**values):
    return json.dumps(values, ensure_ascii=False) + "\n"


def generate(url, payload):
    start = time.monotonic()
    try:
        with requests.post(
            url + ":streamGenerateContent?alt=sse",
            headers=headers(),
            json=payload,
            timeout=(5, 25),
            stream=True,
            allow_redirects=False,
        ) as response:
            if response.status_code != 200:
                message = {
                    400: "Check the Gemini key and model settings.",
                    403: "Gemini access denied.",
                    404: "Gemini model unavailable. Check GEMINI_MODEL.",
                    429: "Gemini quota reached. Retry later.",
                }
                yield line(
                    error=message.get(response.status_code, "Gemini is temporarily unavailable.")
                )
                return
            sent = 0
            finished = False
            for raw in response.iter_lines(chunk_size=None):
                if time.monotonic() - start > 50:
                    break
                if not raw.startswith(b"data:"):
                    continue
                event = json.loads(raw[5:].strip())
                if "error" in event:
                    break
                for candidate in event.get("candidates", [])[:1]:
                    for part in candidate.get("content", {}).get("parts", []):
                        text = part.get("text", "")
                        if not part.get("thought") and text:
                            sent += len(text)
                            if sent > 8000:
                                yield line(error="Response too long. Ask a shorter question.")
                                return
                            yield line(delta=text)
                    if candidate.get("finishReason") == "STOP":
                        finished = True
            if sent and finished:
                yield line(done=True)
            else:
                yield line(
                    error="No complete answer from Gemini. Try a shorter or different question."
                )
    except (requests.RequestException, ValueError, TypeError, AttributeError, KeyError):
        yield line(error="Gemini connection interrupted. Retry or use Farm records.")


@require_POST
@authenticated
@never_cache
@ratelimit(key="user", rate="10/m", method="POST", block=False)
def chat(request):
    if getattr(request, "limited", False):
        return error("Too many chat requests. Try again shortly.", 429)
    if not os.getenv("GEMINI_API_KEY", "").strip():
        return error("Gemini is not configured. Add GEMINI_API_KEY on the server and restart.", 503)
    data = body(request)
    q, lang = data.get("question"), data.get("language", "en-IN")
    turns = data.get("history", [])
    if (
        not isinstance(q, str)
        or not 1 <= len(q.strip()) <= 500
        or not isinstance(lang, str)
        or lang not in LANGUAGES
    ):
        return error("Enter a question of up to 500 characters and select a supported language.")
    if not isinstance(turns, list) or len(turns) > 6 or len(turns) % 2:
        return error("Invalid chat history.")
    contents = []
    for i, turn in enumerate(turns):
        if not isinstance(turn, str) or not turn.strip() or len(turn) > 2000:
            return error("Invalid chat history.")
        contents.append({"role": "model" if i % 2 else "user", "parts": [{"text": turn}]})
    contents.append({"role": "user", "parts": [{"text": q.strip()}]})
    try:
        url = endpoint()
    except ValueError:
        return error("Check the Gemini model name.", 503)
    data = {
        "systemInstruction": {"parts": [{"text": PROMPT + LANGUAGES[lang]}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 1600},
    }
    return StreamingHttpResponse(
        generate(url, data),
        content_type="application/x-ndjson; charset=utf-8",
        headers={"X-Accel-Buffering": "no"},
    )
