"""Diagnose the Azure OpenAI connection without printing secrets.

Reads .env, then sends one tiny chat request to each candidate URL layout and prints the HTTP
status and the start of the response body. Run from the repository root:

    python scripts/check_azure_connection.py
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

endpoint = (os.getenv("AZURE_OPENAI_ENDPOINT") or "").strip()
key = (os.getenv("AZURE_OPENAI_API_KEY") or "").strip()
version = (os.getenv("AZURE_OPENAI_API_VERSION") or "").strip()
deployment = (os.getenv("AZURE_OPENAI_DEPLOYMENT") or "").strip()

print("Endpoint   :", endpoint or "MISSING")
print("API version:", repr(version))
print("Deployment :", repr(deployment))
print("API key    :", f"set ({len(key)} chars)" if key else "MISSING")
if not (endpoint and key and version and deployment):
    raise SystemExit("Fill in every AZURE_OPENAI_* value in .env first.")
if re.search(r"\s|<|>", endpoint + version + deployment):
    print("WARNING: spaces or <placeholders> found in the endpoint, version or deployment.")

base = endpoint.split("?")[0].rstrip("/").split("/deployments/")[0].removesuffix("/openai")
candidates = {
    "gateway (no /openai)": f"{base}/deployments/{deployment}/chat/completions?api-version={version}",
    "standard (/openai)": f"{base}/openai/deployments/{deployment}/chat/completions?api-version={version}",
}
headers = {"api-key": key, "Ocp-Apim-Subscription-Key": key, "Content-Type": "application/json"}
body = {"messages": [{"role": "user", "content": "Reply with: ok"}], "max_completion_tokens": 200}

for name, url in candidates.items():
    try:
        r = requests.post(url, headers=headers, json=body, timeout=60)
        snippet = r.text[:200].replace(key, "***")
        print(f"\n[{name}] {url}\n  -> HTTP {r.status_code}: {snippet}")
    except requests.RequestException as exc:
        print(f"\n[{name}] {url}\n  -> connection error: {exc}")
