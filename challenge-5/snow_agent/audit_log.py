"""R6 - log every prompt and response to Cloud Logging (one structured entry per turn)."""

from __future__ import annotations

import functools
from typing import Any

from . import config


@functools.lru_cache(maxsize=1)
def _logger():
    import google.cloud.logging

    return google.cloud.logging.Client(project=config.PROJECT_ID).logger(config.AUDIT_LOG_NAME)


def build_audit_payload(
    *,
    session_id: str,
    prompt: str,
    response: str,
    input_verdict: dict | None = None,
    output_verdict: dict | None = None,
    blocked_stage: str | None = None,
    user_id: str = "anonymous",
) -> dict[str, Any]:
    return {
        "event": "prompt_response",
        "user_id": user_id,
        "session_id": session_id,
        "prompt": prompt,
        "response": response,
        "model": config.MODEL,
        "input_verdict": input_verdict,
        "output_verdict": output_verdict,
        "blocked": blocked_stage is not None,
        "blocked_stage": blocked_stage,
    }


def log_turn(**kwargs) -> None:
    """Write one structured audit entry. prompt/response must already be PII-redacted."""
    payload = build_audit_payload(**kwargs)
    _logger().log_struct(payload, severity="WARNING" if payload["blocked"] else "INFO")
