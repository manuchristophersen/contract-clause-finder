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

# The same request through the OpenAI SDK, exactly as the notebook builds it.
import httpx  # noqa: E402
from openai import AzureOpenAI  # noqa: E402

http_client = httpx.Client(event_hooks={"request": [lambda req: print("  SDK URL:", str(req.url))]}, timeout=60)
sdk = AzureOpenAI(base_url=f"{base}/deployments/{deployment}", api_key=key, api_version=version,
                  default_headers={"Ocp-Apim-Subscription-Key": key}, http_client=http_client, max_retries=0)
for label, extra in {"SDK without reasoning_effort": {}, "SDK with reasoning_effort=low": {"reasoning_effort": "low"}}.items():
    print(f"\n[{label}]")
    try:
        resp = sdk.chat.completions.create(model=deployment, messages=[{"role": "user", "content": "Reply with: ok"}],
                                           max_completion_tokens=200, **extra)
        print("  -> OK:", repr(resp.choices[0].message.content))
    except Exception as exc:  # noqa: BLE001
        print("  -> ERROR:", type(exc).__name__, str(exc)[:200].replace(key, "***"))
