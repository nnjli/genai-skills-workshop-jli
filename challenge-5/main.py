"""R7 - Cloud Run entrypoint. Serves a themed ADS chat UI at / and the ADK API (/run, sessions)."""

import os

import uvicorn
from fastapi.responses import FileResponse
from google.adk.cli.fast_api import get_fast_api_app

from snow_agent import config

config.use_global_model_endpoint()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# web=False disables the default ADK dev UI so we can serve our own page at / (the REST API
# endpoints — /run, /run_sse, /apps/.../sessions — remain available).
app = get_fast_api_app(agents_dir=BASE_DIR, web=False, allow_origins=["*"])


@app.get("/")
def home():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
