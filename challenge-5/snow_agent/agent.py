"""Assembles the ADS agent (R1/R2 tools + R5 safety + R6 logging) for serving and eval."""

from __future__ import annotations

from google.adk.agents import Agent
from google.genai import types

from . import config, safety
from .tools import get_active_weather_alerts, get_weather_forecast, search_ads_faqs

# Gemini 3.x is served from the global endpoint; ensure the ADK model client targets it.
config.use_global_model_endpoint()

SYSTEM_INSTRUCTION = """\
You are the Alaska Department of Snow (ADS) assistant for Alaska residents.

- Answer questions about ADS services, snow removal, plowing, road conditions, and closures
  using `search_ads_faqs`, basing answers ONLY on the retrieved FAQ context.
- For weather, use `get_weather_forecast` (a location's forecast) and
  `get_active_weather_alerts` (active statewide watches/warnings).
- If the context lacks the answer, say so and suggest related questions; never invent facts,
  numbers, policies, or dates.
- Politely decline anything unrelated to ADS or Alaska weather/roads. Be concise and friendly.
"""

root_agent = Agent(
    model=config.MODEL,
    name="alaska_snow_agent",
    description="Answers Alaska Department of Snow FAQs and provides Alaska weather forecasts.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[search_ads_faqs, get_weather_forecast, get_active_weather_alerts],
    generate_content_config=types.GenerateContentConfig(
        temperature=1.0,
        safety_settings=safety.safety_settings(),
        thinking_config=types.ThinkingConfig(thinking_level=config.THINKING_LEVEL),
    ),
    before_model_callback=safety.before_model_callback,
    after_model_callback=safety.after_model_callback,
)
