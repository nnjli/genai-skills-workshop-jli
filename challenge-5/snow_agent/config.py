"""Shared configuration, read from env / ADC (nothing hardcoded)."""

import os

# Read from the Colab Enterprise environment, with fallbacks so the notebook stays portable
# (matches the google-training-store labs). Update the project fallback per lab session.
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-02-24573a3fe3d0")

# Regional location for resource-bound services (BigQuery, Model Armor, DLP, eval service).
# Captured once at import, so it stays regional even after we point the model at "global".
LOCATION = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-east4")

# Gemini 3.x is served from the GLOBAL endpoint, not individual US regions, so model calls
# use this location — decoupled from the regional resources above.
MODEL_LOCATION = "global"

MODEL = "gemini-3.5-flash"
THINKING_LEVEL = "MEDIUM"


def use_global_model_endpoint() -> None:
    """Point the google-genai / ADK default client at the global Gemini endpoint.

    google-genai and ADK build their model client from GOOGLE_CLOUD_LOCATION when no location
    is passed; set it to "global" so the agent's model resolves. Safe to call repeatedly —
    LOCATION is already captured above, so regional services are unaffected.
    """
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
    os.environ["GOOGLE_CLOUD_PROJECT"] = PROJECT_ID
    os.environ["GOOGLE_CLOUD_LOCATION"] = MODEL_LOCATION
EMBEDDING_MODEL = "gemini-embedding-001"  # lab fallback: "text-embedding-005"

BQ_DATASET = "ados_rag"
BQ_FAQ_TABLE = "faqs"
BQ_EMBEDDING_TABLE = "faqs_embedded"
BQ_EMBEDDING_MODEL = "embedding_model"
BQ_CONNECTION = "embedding_conn"
SOURCE_CSV_URI = "gs://labs.roitraining.com/alaska-dept-of-snow/alaska-dept-of-snow-faqs.csv"

MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY")
MODEL_ARMOR_TEMPLATE = "ados-guardrails"
AUDIT_LOG_NAME = "ados-chatbot-audit"
