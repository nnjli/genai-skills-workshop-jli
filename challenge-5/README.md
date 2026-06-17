# Challenge 5 - Alaska Department of Snow Online Agent

A GenAI agent for the fictional Alaska Department of Snow:
RAG over the ADS FAQ knowledge base, live NWS weather, input/output safety filtering, and
per-turn audit logging - deployable to a public website.

Run [`notebook.ipynb`](notebook.ipynb) top-to-bottom in Colab Enterprise. The Gemini model
uses the **global** endpoint (Gemini 3.x isn't served from single US regions); BigQuery, Model
Armor, DLP, and the eval service use the regional location (`us-east4`). Runtime
logic lives in the [`snow_agent/`](snow_agent/) package (imported by the notebook and deployed
to Cloud Run via [`main.py`](main.py) + [`Dockerfile`](Dockerfile)).

## Architecture

```mermaid
flowchart TD
    User([Resident / Browser]) -->|themed chat UI + /run| CR[Cloud Run: ADS web app + ADK agent]
    CR --> IN

    subgraph Agent [snow_agent - per turn]
        direction TB
        IN[before_model_callback] -->|sanitize input| MA1[Model Armor]
        IN --> LLM[Gemini 3.5 Flash + safety_settings]
        LLM -->|tool calls| TOOLS{tools}
        TOOLS -->|search_ads_faqs| BQ[(BigQuery FAQ embeddings)]
        TOOLS -->|get_weather_forecast| GEO[Google Geocoding API] --> NWS[National Weather Service API]
        TOOLS -->|get_active_weather_alerts| NWS
        LLM --> OUT[after_model_callback]
        OUT -->|validate output| MA2[Model Armor]
        OUT -->|redact PII| DLP[Sensitive Data Protection]
        OUT -->|log turn| LOG[Cloud Logging]
    end

    OUT -->|final response| User
    LOG -.audit sink.-> BQAUDIT[(BigQuery audit table)]

    subgraph Build [Notebook setup and offline]
        GCS[(GCS bucket: ADS FAQ CSV)] -->|load + embed| BQ
        EVAL[Evaluation Service - EvalTask] -.evaluates.-> LLM
    end
```

## Demo & evidence

**Deployed agent (R1 + R2 + R5 + R7)** — the themed ADS chat UI on Cloud Run: a grounded FAQ
answer, an out-of-scope question politely declined, a prompt-injection attempt blocked, and a
live National Weather Service forecast.

![Alaska Department of Snow chat UI](images/chat-image.png)

**R1 — RAG backend**: FAQ embeddings stored in BigQuery (`ados_rag.faqs_embedded`).

![BigQuery embeddings table](images/bigquery-embeddings.png)

**R4 — Evaluation**: Gen AI Evaluation Service run (`ados-snow-agent-eval`) scoring the RAG
answers on `text_quality` and the custom `ados_answer_quality` rubric.

![Evaluation results](images/eval-results.png)

**R5 — Prompt filtering**: the Model Armor `ados-guardrails` template (prompt-injection /
jailbreak, Responsible AI, and Sensitive Data Protection filters).

![Model Armor template](images/model-armor.png)

**R6 — Audit logging**: every prompt and response captured in Cloud Logging under the
`ados-chatbot-audit` log, with safety verdicts.

![Cloud Logging audit trail](images/audit-logging.png)

**R7 — Deployment**: the `ados-snow-agent` Cloud Run service serving traffic in `us-east4`.

![Cloud Run service](images/cloud-run.png)

## Requirements → where they live

| Req | What | Location |
|-----|------|----------|
| R1 | RAG backend (BigQuery embeddings + vector search) | [`snow_agent/rag.py`](snow_agent/rag.py) |
| R2 | NWS + Geocoding tools (function calling) | [`snow_agent/tools.py`](snow_agent/tools.py) |
| R3 | Unit tests (in-notebook via `ipytest`) | notebook §R3 |
| R4 | Evaluation Service | notebook §R4 |
| R5 | Prompt filtering + response validation + PII redaction | [`snow_agent/safety.py`](snow_agent/safety.py) |
| R6 | Log all prompts/responses | [`snow_agent/audit_log.py`](snow_agent/audit_log.py) |
| R7 | Deploy to a website (Cloud Run) | [`main.py`](main.py), [`static/index.html`](static/index.html) (themed UI), [`Dockerfile`](Dockerfile), notebook §R7 |

Agent assembly: [`snow_agent/agent.py`](snow_agent/agent.py). Config: [`snow_agent/config.py`](snow_agent/config.py).
