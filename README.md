# genai-skills-workshop-jli

Submission for the Google Cloud **GenAI Delivery Excellence — Skills Validation Workshop**.
Each challenge is self-contained in the file or folder below.

| Challenge | Topic | Location |
| --- | --- | --- |
| 1 | Gemini Prompt Security | [`day-1-challenge-1.ipynb`](day-1-challenge-1.ipynb) |
| 2 | Programming a RAG System in BigQuery | [`day-1-challenge-2.ipynb`](day-1-challenge-2.ipynb) |
| 3 | Testing and Evaluation | [`day-1-challenge-3.ipynb`](day-1-challenge-3.ipynb) |
| 4 (bonus) | Building Agents with AI Applications | [`challenge-4/`](challenge-4/) |
| 5 | Alaska Department of Snow Online Agent | [`challenge-5/`](challenge-5/) |

## Running the notebooks

The notebooks are written for **Google Colab Enterprise**, where GCP credentials are embedded
in the runtime — no key files or `gcloud auth` needed. Project and region are read from the
environment (`GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`), with fallbacks in code.

1. Open a notebook in **Colab Enterprise** (Google Cloud console → Vertex AI / Agent Platform
   → Colab Enterprise), attached to a runtime in your project.
2. Run the cells **top to bottom**. The first cell `%pip install`s dependencies — **restart the runtime** after install.
3. No local setup is required; everything installs in-notebook.

- **Challenges 1–3** are single, self-contained notebooks — open and run.
- **Challenge 5** is a multi-file project: open [`challenge-5/notebook.ipynb`](challenge-5/notebook.ipynb)
  and run top-to-bottom. Its Setup section installs deps and makes the `snow_agent` package
  importable (it uses the local files, or clones this repo if run standalone), then builds the
  BigQuery RAG store, runs tests + evaluation, and deploys to Cloud Run. The Geocoding API key
  is created automatically (with a paste fallback only if key creation is restricted). See
  [`challenge-5/README.md`](challenge-5/README.md).
- **Challenge 4** is built in the Google Cloud console (no notebook to run); the deliverable is
  the exported agent + screenshots — see [`challenge-4/README.md`](challenge-4/README.md).
