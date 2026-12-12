# Langfuse tracing (optional): records each AI call (prompt, answer, tokens, time, errors) for the dashboard.
# If the keys are missing or Langfuse fails, everything here silently does nothing, so the app never breaks because of tracing.
import atexit
import os
import sys
from contextlib import ExitStack, contextmanager
from typing import Any

from app.config import get_settings

_state: dict[str, Any] = {"client": None, "ready": False}


def _client():
    """Creates the Langfuse client once. The SDK reads its settings from environment variables, so we set them here."""
    if _state["ready"]:
        return _state["client"]
    _state["ready"] = True
    s = get_settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        return None
    os.environ["LANGFUSE_PUBLIC_KEY"] = s.langfuse_public_key
    os.environ["LANGFUSE_SECRET_KEY"] = s.langfuse_secret_key
    os.environ["LANGFUSE_BASE_URL"] = s.langfuse_base_url
    try:
        from langfuse import get_client

        _state["client"] = get_client()
        atexit.register(flush)  # sends anything still waiting when the program exits
    except Exception as exc:  # tracing must never break the app
        print(f"[langfuse] tracing disabled: {exc}", file=sys.stderr)
    return _state["client"]


def check() -> bool:
    """True if Langfuse is configured and the keys and region are accepted."""
    client = _client()
    if client is None:
        return False
    try:
        return bool(client.auth_check())
    except Exception:
        return False


@contextmanager
def trace_generation(name: str, model: str, prompt: str, metadata: dict | None = None):
    """Wraps one AI call. Yields a handle for record_generation (or None when tracing is off)."""
    client = _client()
    if client is None:
        yield None
        return
    with ExitStack() as stack:
        try:
            handle = stack.enter_context(
                client.start_as_current_observation(
                    as_type="generation", name=name, model=model, input=prompt, metadata=metadata
                )
            )
        except Exception as exc:
            print(f"[langfuse] could not start a trace: {exc}", file=sys.stderr)
            handle = None
        yield handle


def record_generation(handle: Any, output: str, input_tokens: int | None, output_tokens: int | None) -> None:
    """Attaches the answer and the token counts to the trace."""
    if handle is None:
        return
    fields: dict[str, Any] = {"output": output}
    usage = {k: v for k, v in (("input", input_tokens), ("output", output_tokens)) if v is not None}
    if usage:
        fields["usage_details"] = usage
    try:
        handle.update(**fields)
    except Exception as exc:
        print(f"[langfuse] could not record the answer: {exc}", file=sys.stderr)


def flush() -> None:
    """Sends queued traces now. Short scripts must call this before they exit."""
    client = _state["client"]
    if client is None:
        return
    try:
        client.flush()
    except Exception:
        pass

def log_event(name: str, input: Any, output: Any, metadata: dict | None = None) -> None:
    """Records one finished event (for example an eval run) as a single trace. Does nothing when tracing is off."""
    client = _client()
    if client is None:
        return
    try:
        with client.start_as_current_observation(as_type="span", name=name, input=input, metadata=metadata) as span:
            span.update(output=output)
    except Exception as exc:
        print(f"[langfuse] could not record {name}: {exc}", file=sys.stderr)    