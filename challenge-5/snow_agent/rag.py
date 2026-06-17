"""R1 - BigQuery RAG backend: one-time build + query-time vector search."""

from __future__ import annotations

import time
from dataclasses import dataclass
from functools import lru_cache

from google.api_core.exceptions import Forbidden, NotFound
from google.cloud import bigquery
from google.cloud import bigquery_connection_v1 as bq_connection

from . import config

_CONNECTION_ROLES = ("roles/bigquery.dataOwner", "roles/aiplatform.user")


@lru_cache(maxsize=1)
def _bq() -> bigquery.Client:
    return bigquery.Client(project=config.PROJECT_ID, location=config.LOCATION)


def _dataset() -> str:
    return f"{config.PROJECT_ID}.{config.BQ_DATASET}"


def _faq_table() -> str:
    return f"{_dataset()}.{config.BQ_FAQ_TABLE}"


def _embedded_table() -> str:
    return f"{_dataset()}.{config.BQ_EMBEDDING_TABLE}"


def _embedding_model() -> str:
    return f"{_dataset()}.{config.BQ_EMBEDDING_MODEL}"


def _ensure_connection() -> str:
    parent = f"projects/{config.PROJECT_ID}/locations/{config.LOCATION}"
    name = f"{parent}/connections/{config.BQ_CONNECTION}"
    client = bq_connection.ConnectionServiceClient()
    try:
        conn = client.get_connection(name=name)
    except NotFound:
        conn = client.create_connection(
            parent=parent,
            connection_id=config.BQ_CONNECTION,
            connection=bq_connection.Connection(
                cloud_resource=bq_connection.CloudResourceProperties()
            ),
        )
    return conn.cloud_resource.service_account_id


def _grant_connection_iam(service_account: str) -> None:
    from google.cloud import resourcemanager_v3
    from google.iam.v1 import iam_policy_pb2

    projects = resourcemanager_v3.ProjectsClient()
    resource = f"projects/{config.PROJECT_ID}"
    member = f"serviceAccount:{service_account}"
    policy = projects.get_iam_policy(
        request=iam_policy_pb2.GetIamPolicyRequest(resource=resource)
    )
    changed = False
    for role in _CONNECTION_ROLES:
        binding = next((b for b in policy.bindings if b.role == role), None)
        if binding is None:
            policy.bindings.add(role=role, members=[member])
            changed = True
        elif member not in binding.members:
            binding.members.append(member)
            changed = True
    if changed:
        projects.set_iam_policy(
            request=iam_policy_pb2.SetIamPolicyRequest(resource=resource, policy=policy)
        )


def build_rag_store(verbose: bool = True, iam_propagation_seconds: int = 120) -> None:
    """Idempotently build the RAG backend: dataset, FAQ table, connection+IAM, model, embeddings."""
    if not config.PROJECT_ID:
        raise RuntimeError("GOOGLE_CLOUD_PROJECT is not set.")
    log = print if verbose else (lambda *_: None)
    bq = _bq()

    dataset = bigquery.Dataset(_dataset())
    dataset.location = config.LOCATION
    bq.create_dataset(dataset, exists_ok=True)

    bq.query(
        f"""
        LOAD DATA OVERWRITE `{_faq_table()}` (question STRING, answer STRING)
        FROM FILES (format='CSV', skip_leading_rows=1, uris=['{config.SOURCE_CSV_URI}'])
        """
    ).result()
    rows = next(bq.query(f"SELECT COUNT(*) n FROM `{_faq_table()}`").result()).n
    if rows == 0:
        raise RuntimeError(f"No rows loaded from {config.SOURCE_CSV_URI}")
    log(f"Loaded {rows} FAQ rows.")

    service_account = _ensure_connection()
    _grant_connection_iam(service_account)
    log(f"Connection SA: {service_account}; waiting {iam_propagation_seconds}s for IAM.")
    time.sleep(iam_propagation_seconds)

    bq.query(
        f"""
        CREATE OR REPLACE MODEL `{_embedding_model()}`
        REMOTE WITH CONNECTION `{config.PROJECT_ID}.{config.LOCATION}.{config.BQ_CONNECTION}`
        OPTIONS (ENDPOINT = '{config.EMBEDDING_MODEL}')
        """
    ).result()

    embed_sql = f"""
        CREATE OR REPLACE TABLE `{_embedded_table()}` AS
        SELECT * FROM ML.GENERATE_EMBEDDING(
            MODEL `{_embedding_model()}`,
            (SELECT question, answer, CONCAT(question, ' ', answer) AS content FROM `{_faq_table()}`)
        )
    """
    try:
        bq.query(embed_sql).result()
    except Forbidden:
        time.sleep(120)  # IAM still propagating
        bq.query(embed_sql).result()
    log("RAG store ready.")


@dataclass(frozen=True)
class FaqMatch:
    question: str
    answer: str
    distance: float


def vector_search(query: str, top_k: int = 5) -> list[FaqMatch]:
    """Return the top_k FAQ entries most similar to query (nearest first)."""
    if not query or not query.strip():
        raise ValueError("query must be a non-empty string")
    if top_k < 1:
        raise ValueError("top_k must be >= 1")

    sql = f"""
    SELECT base.question AS question, base.answer AS answer, distance
    FROM VECTOR_SEARCH(
        TABLE `{_embedded_table()}`,
        'ml_generate_embedding_result',
        (SELECT ml_generate_embedding_result, content
         FROM ML.GENERATE_EMBEDDING(MODEL `{_embedding_model()}`, (SELECT @query AS content))),
        top_k => @top_k,
        distance_type => 'COSINE'
    )
    ORDER BY distance
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("query", "STRING", query),
            bigquery.ScalarQueryParameter("top_k", "INT64", top_k),
        ]
    )
    rows = _bq().query(sql, job_config=job_config).result()
    return [FaqMatch(r["question"], r["answer"], float(r["distance"])) for r in rows]


def format_context(matches: list[FaqMatch]) -> str:
    return "\n\n".join(f"Question: {m.question}\nAnswer: {m.answer}" for m in matches)
