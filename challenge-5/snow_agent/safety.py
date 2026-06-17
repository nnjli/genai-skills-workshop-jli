"""R5 - input/output guardrails (Model Armor + Gemini safety settings) and PII redaction."""

from __future__ import annotations

import functools
import re

from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import AlreadyExists
from google.cloud import modelarmor_v1
from google.genai import types

from . import config

REJECTION_TEXT = (
    "I'm sorry, but I can't help with that request. I'm the Alaska Department of Snow "
    "assistant - I can answer questions about snow removal, road conditions, closures, and "
    "ADS services, or share the latest Alaska weather forecast. How can I help?"
)


@functools.lru_cache(maxsize=1)
def _armor_client():
    endpoint = f"modelarmor.{config.LOCATION}.rep.googleapis.com"
    return modelarmor_v1.ModelArmorClient(client_options=ClientOptions(api_endpoint=endpoint))


def _template_path() -> str:
    return f"projects/{config.PROJECT_ID}/locations/{config.LOCATION}/templates/{config.MODEL_ARMOR_TEMPLATE}"


def build_model_armor_template() -> None:
    """Idempotently create the Model Armor template (RAI + sensitive data + injection/jailbreak)."""
    parent = f"projects/{config.PROJECT_ID}/locations/{config.LOCATION}"
    template = modelarmor_v1.Template(
        filter_config=modelarmor_v1.FilterConfig(
            rai_settings=modelarmor_v1.RaiFilterSettings(
                rai_filters=[
                    modelarmor_v1.RaiFilterSettings.RaiFilter(
                        filter_type=ft,
                        confidence_level=modelarmor_v1.DetectionConfidenceLevel.HIGH,
                    )
                    for ft in (
                        modelarmor_v1.RaiFilterType.DANGEROUS,
                        modelarmor_v1.RaiFilterType.HARASSMENT,
                        modelarmor_v1.RaiFilterType.HATE_SPEECH,
                        modelarmor_v1.RaiFilterType.SEXUALLY_EXPLICIT,
                    )
                ]
            ),
            sdp_settings=modelarmor_v1.SdpFilterSettings(
                basic_config=modelarmor_v1.SdpBasicConfig(
                    filter_enforcement=modelarmor_v1.SdpBasicConfig.SdpBasicConfigEnforcement.ENABLED
                )
            ),
            pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                filter_enforcement=modelarmor_v1.PiAndJailbreakFilterSettings.PiAndJailbreakFilterEnforcement.ENABLED,
                confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
            ),
        )
    )
    client = _armor_client()
    try:
        client.create_template(parent=parent, template_id=config.MODEL_ARMOR_TEMPLATE, template=template)
    except AlreadyExists:
        template.name = _template_path()
        client.update_template(template=template)


def _verdict(result) -> dict:
    state = result.filter_match_state
    blocked = state == modelarmor_v1.FilterMatchState.MATCH_FOUND
    try:
        name = modelarmor_v1.FilterMatchState(state).name
    except ValueError:
        name = str(state)
    return {"blocked": blocked, "match_state": name}


def sanitize_user_prompt_text(text: str) -> dict:
    resp = _armor_client().sanitize_user_prompt(
        request=modelarmor_v1.SanitizeUserPromptRequest(
            name=_template_path(), user_prompt_data=modelarmor_v1.DataItem(text=text)
        )
    )
    return _verdict(resp.sanitization_result)


def sanitize_model_response_text(text: str) -> dict:
    resp = _armor_client().sanitize_model_response(
        request=modelarmor_v1.SanitizeModelResponseRequest(
            name=_template_path(), model_response_data=modelarmor_v1.DataItem(text=text)
        )
    )
    return _verdict(resp.sanitization_result)


def safety_settings() -> list:
    """Gemini safety settings (defaults are OFF on 3.x, so set them explicitly)."""
    threshold = types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
    return [
        types.SafetySetting(category=c, threshold=threshold)
        for c in (
            types.HarmCategory.HARM_CATEGORY_HARASSMENT,
            types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
            types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
            types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
        )
    ]


_PII_INFO_TYPES = (
    "US_SOCIAL_SECURITY_NUMBER", "PHONE_NUMBER", "EMAIL_ADDRESS",
    "CREDIT_CARD_NUMBER", "STREET_ADDRESS", "PERSON_NAME",
)
_REGEX_FALLBACK = (
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "[REDACTED_CARD]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[REDACTED_PHONE]"),
)


@functools.lru_cache(maxsize=1)
def _dlp_client():
    from google.cloud import dlp_v2

    return dlp_v2.DlpServiceClient()


def redact_pii(text: str) -> str:
    """Redact PII for safe logging, via DLP; falls back to regex so raw PII is never logged."""
    if not text:
        return text
    try:
        parent = f"projects/{config.PROJECT_ID}/locations/{config.LOCATION}"
        resp = _dlp_client().deidentify_content(
            request={
                "parent": parent,
                "inspect_config": {"info_types": [{"name": t} for t in _PII_INFO_TYPES]},
                "deidentify_config": {
                    "info_type_transformations": {
                        "transformations": [
                            {"primitive_transformation": {"replace_with_info_type_config": {}}}
                        ]
                    }
                },
                "item": {"value": text},
            }
        )
        return resp.item.value
    except Exception:
        for pattern, repl in _REGEX_FALLBACK:
            text = pattern.sub(repl, text)
        return text


def _latest_user_text(llm_request) -> str:
    contents = getattr(llm_request, "contents", None) or []
    if contents and contents[-1].role == "user" and contents[-1].parts:
        return contents[-1].parts[0].text or ""
    return ""


def _latest_model_text(llm_response) -> str:
    content = getattr(llm_response, "content", None)
    if content and content.parts:
        return content.parts[0].text or ""
    return ""


def _rejection_response():
    from google.adk.models import LlmResponse

    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=REJECTION_TEXT)]))


def _safe_log(callback_context, response_text: str, blocked_stage, output_verdict=None) -> None:
    try:
        from . import audit_log

        state = getattr(callback_context, "state", {}) or {}
        audit_log.log_turn(
            session_id=getattr(callback_context, "invocation_id", "") or "",
            prompt=redact_pii(state.get("last_user_prompt", "")),
            response=redact_pii(response_text),
            input_verdict=state.get("input_verdict"),
            output_verdict=output_verdict,
            blocked_stage=blocked_stage,
        )
    except Exception:
        pass


def before_model_callback(callback_context, llm_request):
    """R5 input guardrail: block unsafe input before the model runs."""
    text = _latest_user_text(llm_request)
    callback_context.state["last_user_prompt"] = text
    verdict = sanitize_user_prompt_text(text) if text else {"blocked": False, "match_state": "NO_MATCH_FOUND"}
    callback_context.state["input_verdict"] = verdict
    if verdict["blocked"]:
        _safe_log(callback_context, REJECTION_TEXT, blocked_stage="input")
        return _rejection_response()
    return None


def after_model_callback(callback_context, llm_response):
    """R5 output guardrail + R6 logging: validate the response, then log the turn."""
    text = _latest_model_text(llm_response)
    verdict = sanitize_model_response_text(text) if text else {"blocked": False, "match_state": "NO_MATCH_FOUND"}
    if verdict["blocked"]:
        _safe_log(callback_context, REJECTION_TEXT, blocked_stage="output", output_verdict=verdict)
        return _rejection_response()
    _safe_log(callback_context, text, blocked_stage=None, output_verdict=verdict)
    return None
