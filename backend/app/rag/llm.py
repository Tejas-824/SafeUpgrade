# Provider-neutral LLM client. Groq, Gemini and Ollama all speak the same OpenAI-style API,
# so switching provider is only a .env change (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL).
import json, time
from collections.abc import Iterator

import httpx

from app.config import get_settings


class LLMError(Exception):
    """Any LLM failure, with a message that is safe to show to the user."""


def _request_parts(system: str, user: str, stream: bool) -> tuple[str, dict, dict]:
    s = get_settings()
    if not s.llm_api_key:
        raise LLMError("LLM_API_KEY is not set in backend/.env.")
    url = f"{s.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {s.llm_api_key}", "Content-Type": "application/json"}
    body = {
        "model": s.llm_model,
        "temperature": 0.1,  # low = factual and repeatable, which suits a report built from sources
        "stream": stream,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    if s.llm_reasoning_effort:
       body["reasoning_effort"] = s.llm_reasoning_effort
    return url, headers, body


def _raise_for_status(resp: httpx.Response) -> None:
    if resp.status_code == 401:
        raise LLMError("The LLM API key was rejected. Check LLM_API_KEY.")
    if resp.status_code == 404:
        raise LLMError("The LLM model was not found. Check LLM_MODEL.")
    if resp.status_code == 429:
        raise LLMError("The free LLM quota is used up for now. Try again in a minute.")
    if resp.status_code >= 400:
        raise LLMError(f"The LLM provider returned an error ({resp.status_code}).")

    RETRY_STATUS = {429, 500, 502, 503, 504}


def _retry_delay(resp: httpx.Response) -> float:
    """Wait before the one retry: the provider's Retry-After hint, kept between 1 and 8 seconds."""
    try:
        return min(8.0, max(1.0, float(resp.headers.get("retry-after", "2"))))
    except ValueError:
        return 2.0


def generate(system: str, user: str) -> str:
    """One full answer as text. Retries once on a rate limit or a temporary provider error."""
    url, headers, body = _request_parts(system, user, stream=False)
    timeout = get_settings().llm_timeout_seconds
    resp: httpx.Response | None = None
    for attempt in (1, 2):
        try:
            resp = httpx.post(url, headers=headers, json=body, timeout=timeout)
        except httpx.TransportError as exc:
            if attempt == 2:
                raise LLMError("Could not reach the LLM provider.") from exc
            time.sleep(2)
            continue
        if resp.status_code in RETRY_STATUS and attempt == 1:
            time.sleep(_retry_delay(resp))
            continue
        break
    if resp is None:
        raise LLMError("Could not reach the LLM provider.")
    _raise_for_status(resp)
    try:
        return resp.json()["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError("The LLM returned an unexpected response.") from exc

def stream_generate(system: str, user: str) -> Iterator[str]:
    """Yields the answer piece by piece (used later for the streaming chat UI)."""
    url, headers, body = _request_parts(system, user, stream=True)
    try:
        with httpx.stream("POST", url, headers=headers, json=body, timeout=get_settings().llm_timeout_seconds) as resp:
            if resp.status_code >= 400:
                resp.read()
                _raise_for_status(resp)
            for line in resp.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                try:
                    delta = json.loads(data)["choices"][0]["delta"].get("content")
                except (KeyError, IndexError, ValueError):
                    continue
                if delta:
                    yield delta
    except httpx.TransportError as exc:
        raise LLMError("The connection to the LLM provider was interrupted.") from exc