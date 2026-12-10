"""OpenAI-compatible LLM client with bounded, safe retries."""

from __future__ import annotations

import time
import json
import logging
import ssl
from threading import Lock
from typing import Any, Dict, List, Optional

from openai import APIConnectionError, APIError, APITimeoutError, OpenAI

from ..config import settings
from ..budget import (
    remaining,
    reserve_tokens,
    record_provider_usage,
    record_evaluation_event,
    provider_event,
    BudgetExceeded,
    CapacityExceeded,
)
from ..evaluation import charge_provider_attempt

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """A safe, classified model failure suitable for metrics and user fallback."""

    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


_OPENAI_CLIENT: OpenAI | None = None
_OPENAI_CLIENT_LOCK = Lock()


def _client() -> OpenAI:
    global _OPENAI_CLIENT
    if not settings.llm_api_key:
        raise LLMError("model_not_configured")
    if _OPENAI_CLIENT is None:
        with _OPENAI_CLIENT_LOCK:
            if _OPENAI_CLIENT is None:
                # SDK retries are disabled so all retry policy is explicit and testable here.
                _OPENAI_CLIENT = OpenAI(
                    base_url=settings.llm_base_url,
                    api_key=settings.llm_api_key,
                    timeout=settings.llm_timeout,
                    max_retries=0,
                )
    return _OPENAI_CLIENT


def close_llm_client() -> None:
    global _OPENAI_CLIENT
    with _OPENAI_CLIENT_LOCK:
        if _OPENAI_CLIENT is not None:
            _OPENAI_CLIENT.close()
            _OPENAI_CLIENT = None


def _failure_category(error: Exception) -> tuple[str, bool]:
    """Classify provider failures without retaining provider messages or payloads."""
    status = getattr(error, "status_code", None)
    if isinstance(error, (TimeoutError, APITimeoutError)):
        return "model_timeout", True
    if isinstance(error, (ConnectionError, APIConnectionError)):
        return "model_connection_error", True
    if status == 429:
        return "model_rate_limited", True
    if isinstance(status, int) and status >= 500:
        return "model_server_error", True
    return "model_request_error", False


def _log_connection_failure(error: Exception) -> None:
    causes = []
    cause = error
    for _ in range(6):
        if cause is None:
            break
        detail = {"type": type(cause).__name__}
        if isinstance(cause, OSError) and cause.errno is not None:
            detail["errno"] = cause.errno
        if isinstance(cause, ssl.SSLCertVerificationError):
            detail["reason"] = "certificate_verification_failed"
        else:
            reason = {
                "Server disconnected without sending a response.": "peer_closed_before_response",
                "peer closed connection without sending complete message body (incomplete chunked read)": "peer_closed_incomplete_body",
            }.get(str(cause))
            if reason:
                detail["reason"] = reason
        causes.append(detail)
        cause = cause.__cause__ or cause.__context__
    # Exception messages can contain provider URLs, headers or credentials.
    logger.warning("Model connection failed category=%s causes=%s", "model_connection_error", json.dumps(causes))


def chat_with_tools(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
) -> Any:
    """Call the model; only safe, read-only model calls receive bounded retries."""
    client = _client()
    request: Dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
    }
    if tools:
        request["tools"] = tools
        request["tool_choice"] = "auto"
    if settings.llm_model in {"gpt-6-luna", "gpt-6-sol"}:
        # These models require non-reasoning mode for Chat Completions tool calls.
        request["reasoning_effort"] = "none"
        request["max_completion_tokens"] = settings.max_output_tokens
    else:
        request["max_tokens"] = settings.max_output_tokens

    last_category = "model_request_error"
    for attempt in range(settings.llm_max_retries + 1):
        try:
            timeout = min(settings.llm_timeout, remaining())
            units = (
                len(json.dumps(request, ensure_ascii=False).encode("utf-8"))
                + settings.max_output_tokens
            )
            reserve_tokens(units)
            request["timeout"] = timeout
            charge_provider_attempt(units)
            if settings.evaluation_run_id:
                started = time.perf_counter()
                response = None
                try:
                    response = client.chat.completions.create(**request)
                finally:
                    record_evaluation_event(provider_event(
                        response, round((time.perf_counter() - started) * 1000)
                    ))
            else:
                response = client.chat.completions.create(**request)
            record_provider_usage(getattr(response, "usage", None))
            remaining()
            if not response.choices:
                raise LLMError("model_empty_response")
            choice = response.choices[0]
            # A length stop can cut off both prose and tool arguments. Never
            # publish it as completion or dispatch its proposed tools.
            if getattr(choice, "finish_reason", None) == "length":
                raise LLMError("model_output_truncated")
            return choice.message
        except LLMError:
            raise
        except (BudgetExceeded, CapacityExceeded) as error:
            raise LLMError(str(error)) from None
        except (APIError, TimeoutError, ConnectionError) as error:
            last_category, retryable = _failure_category(error)
            if last_category == "model_connection_error":
                _log_connection_failure(error)
            if not retryable or attempt >= settings.llm_max_retries:
                raise LLMError(last_category) from None
            # Backoff applies before repeating only the provider request; tools are not retried.
            time.sleep(0.2 * (2**attempt))
    raise LLMError(last_category)


def is_available() -> bool:
    return bool(settings.llm_api_key)
