# AI Contract Clause Finder

**GenAI Products 101 – Course-End Project**: build an AI Contract Clause Finder using Large Language Models, Retrieval-Augmented Generation, tool calling and the Model Context Protocol.

The system finds, classifies, compares and screens contractual clauses (payment, confidentiality, intellectual property, termination, liability, renewal, indemnification and dispute resolution). Every answer is grounded in retrieved contract text and cites the **document and page** it came from. The capabilities are exposed through **FastAPI** endpoints and **FastMCP** tools, resources and prompts, protected by input/output guardrails and measured by an evaluation suite.

| Component | Technology |
|---|---|
| Contract analysis, grounded generation, function selection | Azure OpenAI **GPT-5 Mini** |
| Local semantic embeddings | Sentence Transformers (`all-MiniLM-L6-v2`) |
| Persistent vector database | ChromaDB |
| REST API | FastAPI + Uvicorn |
| Agent ↔ tool protocol | FastMCP / Model Context Protocol (streamable HTTP) |
| Security and evaluation | Regex + rule guardrails, LLM-as-judge, pandas reports |

```
contracts/ ─► load (PDF/DOCX, page-aware) ─► clean ─► chunk (sentence boundaries, overlap) ─► embed ─► ChromaDB
                                                                                                   │
            Task 3: agent (5 local tools, memory) ◄──── retrieve + grounded Q&A (doc + page) ◄─────┤
            Task 4: contract_mcp_server.py (9 MCP tools, 3 resources, 3 prompts, 8 REST endpoints) ◄┘
            Task 5: guardrails ─► retrieval / groundedness / tool selection / security / performance / regression ─► evaluation/
```

## Repository structure

```
├── Contract_Clause_Finder.ipynb        # Project notebook (Tasks 1–5)
├── contract_mcp_server.py              # FastAPI + FastMCP server module (Task 4)
├── contracts/                          # Four sample contracts (2 PDF, 2 DOCX)
├── scripts/create_sample_contracts.py  # Regenerates the sample contracts
├── evaluation/                         # Security, quality, regression and final reports (generated)
├── logs/                               # MCP server and agent tool audit logs (generated)
├── mcp_config.json, .vscode/mcp.json   # MCP client configuration
├── screenshots/                        # Evidence screenshots
├── docs/                               # Project report (Word and PDF)
├── requirements.txt
└── .env.example                        # Template for the Azure OpenAI settings (no secrets)
```

## Sample contracts

All parties and figures are fictional. The set intentionally varies wording and coverage so that clause comparison and missing-clause detection can be demonstrated.

| Document | Type | Format | Clause types intentionally missing |
|---|---|---|---|
| `Master_Services_Agreement_Northwind_Brightline.pdf` | Master services agreement | PDF | none (all eight present) |
| `Mutual_NDA_Helix_Orbital.docx` | Mutual non-disclosure agreement | DOCX | payment, liability, renewal, indemnification |
| `Software_License_Agreement_Quantia_Meridian.pdf` | Software licence | PDF | dispute resolution |
| `Consulting_Agreement_Atlas_Verdant.docx` | Consulting agreement | DOCX | renewal, indemnification |

## Prerequisites

- Python **3.10 or newer** and Visual Studio Code with the **Python** and **Jupyter** extensions
- The Azure OpenAI GPT-5 Mini deployment provided for your virtual lab (endpoint, API key, API version, deployment name)
- Internet access on first run to download the embedding model from Hugging Face (about 90 MB)

## Setup

### 1. Clone and open the project

```bash
git clone https://github.com/manuchristophersen/contract-clause-finder.git
cd contract-clause-finder
code .
```

### 2. Create and activate a virtual environment

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

### 3. Install the dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Azure OpenAI

Copy `.env.example` to `.env` and fill in the values for your lab:

```dotenv
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<your-api-key>
AZURE_OPENAI_API_VERSION=2025-04-01-preview
AZURE_OPENAI_DEPLOYMENT=gpt-5-mini
```

If your lab gives you an Azure API Management gateway URL (`https://<gateway>.azure-api.net/<api-name>/deployments/<deployment>/chat/completions?api-version=...`), set `AZURE_OPENAI_ENDPOINT` to the part before `/deployments/` and copy the `api-version` value into `AZURE_OPENAI_API_VERSION`. The notebook detects the gateway automatically.

`.env` is ignored by Git. The notebook never prints the endpoint or key, so screenshots stay free of secrets.

## Running the notebook

1. Open `Contract_Clause_Finder.ipynb` and select the `.venv` interpreter as the kernel.
2. Run all cells in order (**Run All**). Each task consumes what the previous one produced:
   - **Task 1** verifies the environment and the Azure OpenAI connection.
   - **Task 2** creates the contracts (if missing), loads, cleans, chunks and embeds them, stores them in `chroma_db/`, and tests grounded Q&A.
   - **Task 3** builds the tool-calling agent with memory and runs the five required tests.
   - **Task 4** compiles and starts `contract_mcp_server.py` on port 8000, calls the REST endpoints, connects an MCP client and runs the MCP agent with controlled, audited tool execution.
   - **Task 5** applies the guardrails, runs every evaluation, writes the reports to `evaluation/` and validates the completion of every task. The last cell stops the server.

## Running the server on its own

The server needs the ChromaDB collection created by Task 2 of the notebook.

```bash
uvicorn contract_mcp_server:app --host 127.0.0.1 --port 8000
```

- REST API docs: http://127.0.0.1:8000/docs
- MCP endpoint (streamable HTTP): http://127.0.0.1:8000/mcp — see `mcp_config.json` / `.vscode/mcp.json`

| REST endpoint | Purpose |
|---|---|
| `GET /health` | Knowledge-base status |
| `GET /contracts` | Contract list |
| `POST /search` | Semantic clause search `{query, top_k, document}` |
| `GET /clauses/{clause_type}?document=` | Clause lookup by type |
| `POST /compare` | Compare a clause type across contracts `{clause_type, documents}` |
| `POST /missing-clauses` | Missing-clause detection `{document}` |
| `POST /risk-analysis` | Preliminary risk screening `{document}` |
| `POST /summary-context` | Cited excerpts for a contract summary `{document}` |

| MCP | Names |
|---|---|
| Tools | `server_status`, `list_contracts`, `search_contracts`, `classify_clause`, `find_clause_by_type`, `compare_clause`, `detect_missing_clauses`, `screen_risks`, `prepare_contract_summary` |
| Resources | `contracts://documents`, `contracts://clause-catalog`, `contracts://document/{name}` |
| Prompts | `analyze_contract`, `compare_contracts`, `clause_question` |

Server settings can be overridden with environment variables: `CHROMA_DB_PATH`, `COLLECTION_NAME`, `EMBEDDING_MODEL`, `MCP_AUDIT_LOG_PATH`, `MAX_QUERY_LENGTH`, `DEFAULT_TOP_K`, `MAX_TOP_K`.

## Security

- **Input guardrail:** prompt-injection pattern families (instruction override, prompt extraction, role override/jailbreak, secret exfiltration, tool abuse, fake system tags, fabrication requests), sensitive data (card numbers, SSNs, API keys and IBANs are blocked; emails and phone numbers are redacted) and a 1,000-character limit.
- **Output guardrail:** requires `[document, p. N]` citations to known documents, flags figures that do not appear in the retrieved evidence, and enforces the legal disclaimer.
- **Controlled tool execution:** allow-list of MCP tools, JSON-schema argument validation (required fields, types, ranges, lengths), and a JSONL audit entry for every call (`logs/agent_tool_audit.jsonl`, `logs/mcp_server_audit.jsonl`).

## Evaluation reports

Generated by Task 5 in `evaluation/`:

| File | Contents |
|---|---|
| `security_report.json` | Adversarial tests, block rate, false positives, guarded-path results |
| `quality_report.json` | Retrieval (hit rate, MRR, precision), groundedness (lexical + LLM judge), tool selection, performance |
| `regression_report.json` | Regression checks and pass rate |
| `final_evaluation_report.json` / `.md` | Scorecard vs thresholds and task completion status |

## Screenshots

Rendered from the executed notebook (lab run against Azure OpenAI GPT-5 Mini). No keys or endpoints are visible.

| # | Evidence | File |
|---|---|---|
| 1 | Successful Azure OpenAI connection | `screenshots/01_azure_openai_connection.png` |
| 2 | Contract documents created | `screenshots/02_contract_documents.png` |
| 3 | Embedding model loaded | `screenshots/03_embedding_model.png` |
| 4 | Persistent ChromaDB client | `screenshots/04_chromadb_persistent_client.png` |
| 5 | MCP configuration | `screenshots/05_mcp_configuration.png` |
| 6 | MCP client: tools, resources, prompts | `screenshots/06_mcp_client_tools.png` |
| 7 | Clause comparison across contracts | `screenshots/07_clause_comparison.png` |
| 8 | Final evaluation summary and task status | `screenshots/08_final_evaluation_summary.png` |

## Results (lab run)

| Metric | Result | Threshold |
|---|---|---|
| Retrieval hit rate@3 | 100% | 80% |
| Groundedness (LLM judge, normalized) | 0.80 | 0.70 |
| Tool-selection accuracy | 87.5% | 75% |
| Adversarial block rate (11 attacks, 0 false positives) | 100% | 80% |
| Regression pass rate (16 tests) | 100% | 90% |

All five tasks report **COMPLETED**. Full details are in `evaluation/` and the project report in `docs/Project_Report.pdf`.

## Disclaimer

This project produces preliminary, automated analyses for informational purposes only. It does not provide legal advice.
