"""AI Contract Clause Finder - FastAPI + FastMCP server module (Task 4).

Exposes the contract-analysis capabilities built in the notebook as:

* Model Context Protocol (MCP) tools, resources and prompts (FastMCP, streamable HTTP at ``/mcp``)
* Equivalent REST endpoints (FastAPI)

The server reads the persistent ChromaDB collection created in Task 2. It does not call the
language model: every tool returns retrieved evidence (text, source document and page) so that
the calling agent can produce a grounded, cited answer.

Run it with:
    uvicorn contract_mcp_server:app --host 127.0.0.1 --port 8000

All results are preliminary and informational only; they are not legal advice.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from functools import lru_cache, wraps
from pathlib import Path
from typing import Annotated, Any, Callable

import chromadb
from fastapi import FastAPI, HTTPException
from fastmcp import FastMCP
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Configuration (every value can be overridden with an environment variable)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent


def _path_setting(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default))
    return value if value.is_absolute() else BASE_DIR / value


CONFIG: dict[str, Any] = {
    "server_name": "Contract Clause Finder",
    "server_version": "1.0.0",
    "contracts_dir": _path_setting("CONTRACTS_DIR", "contracts"),
    "chroma_db_path": _path_setting("CHROMA_DB_PATH", "chroma_db"),
    "collection_name": os.getenv("COLLECTION_NAME", "contract_clauses"),
    "embedding_model": os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
    "audit_log_path": _path_setting("MCP_AUDIT_LOG_PATH", "logs/mcp_server_audit.jsonl"),
    "max_query_length": int(os.getenv("MAX_QUERY_LENGTH", "500")),
    "default_top_k": int(os.getenv("DEFAULT_TOP_K", "5")),
    "max_top_k": int(os.getenv("MAX_TOP_K", "10")),
}

LEGAL_DISCLAIMER = (
    "This output is a preliminary, automated analysis for informational purposes only and does not "
    "constitute legal advice. Review all findings with a qualified legal professional."
)

# ---------------------------------------------------------------------------
# Clause catalog
# ---------------------------------------------------------------------------
CLAUSE_CATALOG: dict[str, dict[str, Any]] = {
    "payment": {
        "label": "Payment",
        "description": "Fees, compensation, invoicing schedule, payment due dates, late payment interest and taxes.",
        "patterns": [r"\bpayments?\b", r"\bpay\b", r"\bfees?\b", r"\binvoic", r"\bcompensat", r"\bremit",
                     r"\blate payment", r"\binterest\b", r"\bhourly rate\b", r"\bexpenses\b"],
        "aliases": ["payment", "payments", "fees", "fee", "pricing", "compensation", "invoice", "invoicing", "billing"],
    },
    "confidentiality": {
        "label": "Confidentiality",
        "description": "Obligations to keep information secret, permitted disclosures, exclusions and survival period.",
        "patterns": [r"\bconfidential", r"\bproprietary information\b", r"\bnon-disclosure\b", r"\bsecrecy\b",
                     r"\btrade secrets?\b", r"\bnot disclose\b", r"\bnon-public\b"],
        "aliases": ["confidentiality", "confidential", "nda", "non-disclosure", "secrecy", "proprietary information"],
    },
    "intellectual_property": {
        "label": "Intellectual Property",
        "description": "Ownership of intellectual property, licences granted, deliverables, work product and inventions.",
        "patterns": [r"\bintellectual property\b", r"\bpatents?\b", r"\bcopyrights?\b", r"\bownership\b",
                     r"\blicen[cs]e\b", r"\bworks? made for hire\b", r"\bwork product\b", r"\bbackground ip\b",
                     r"\bderivative works?\b"],
        "aliases": ["intellectual property", "ip", "ownership", "licence", "license", "work product", "inventions"],
    },
    "termination": {
        "label": "Termination",
        "description": "Rights to end the agreement, notice periods, termination for breach or convenience and consequences.",
        "patterns": [r"\bterminat", r"\bcease\b", r"\bend this agreement\b", r"\bmaterial breach\b",
                     r"\bfor convenience\b"],
        "aliases": ["termination", "terminate", "cancellation", "cancel", "exit", "end of agreement"],
    },
    "liability": {
        "label": "Limitation of Liability",
        "description": "Caps on liability, exclusions of indirect or consequential damages and uncapped liabilities.",
        "patterns": [r"\bliabilit", r"\bliable\b", r"\bconsequential damages\b", r"\blost profits\b",
                     r"\bloss of profits\b", r"\bpunitive\b"],
        "aliases": ["liability", "limitation of liability", "liability cap", "damages", "limitation"],
    },
    "renewal": {
        "label": "Renewal",
        "description": "Initial term, automatic renewal, renewal periods, non-renewal notice and renewal price increases.",
        "patterns": [r"\brenew", r"\bnon-renewal\b", r"\brenewal term\b", r"\bsubscription term\b",
                     r"\bsuccessive\b"],
        "aliases": ["renewal", "auto-renewal", "auto renewal", "automatic renewal", "renew", "extension", "term"],
    },
    "indemnification": {
        "label": "Indemnification",
        "description": "Obligations to indemnify, defend and hold harmless the other party against third-party claims.",
        "patterns": [r"\bindemnif", r"\bindemnit", r"\bhold harmless\b", r"\bdefend\b"],
        "aliases": ["indemnification", "indemnity", "indemnify", "hold harmless"],
    },
    "dispute_resolution": {
        "label": "Dispute Resolution",
        "description": "Governing law, jurisdiction, courts, negotiation, mediation and arbitration of disputes.",
        "patterns": [r"\bdisputes?\b", r"\barbitrat", r"\bmediation\b", r"\bjurisdiction\b", r"\bgoverning law\b",
                     r"\bgoverned by\b", r"\bcourts?\b", r"\blitigation\b"],
        "aliases": ["dispute resolution", "dispute", "disputes", "arbitration", "governing law", "jurisdiction",
                    "mediation", "litigation"],
    },
}
CLAUSE_TYPES = list(CLAUSE_CATALOG)
# A chunk is considered to contain a clause when catalog patterns match at least this many times.
MIN_PATTERN_HITS = 2


def normalize_clause_type(value: str) -> str | None:
    """Map free text such as 'IP', 'NDA terms' or 'auto-renewal' to a catalog key."""
    if not value:
        return None
    text = value.strip().lower().replace("-", " ").replace("_", " ")
    for key in CLAUSE_TYPES:
        if text == key.replace("_", " "):
            return key
    for key, info in CLAUSE_CATALOG.items():
        if any(text == alias.replace("-", " ") for alias in info["aliases"]):
            return key
    for key, info in CLAUSE_CATALOG.items():
        if any(alias.replace("-", " ") in text for alias in info["aliases"] if len(alias) > 3):
            return key
    return None


def keyword_clause_occurrences(text: str) -> dict[str, int]:
    """Total number of catalog pattern matches for each clause type (used for presence detection)."""
    lowered = text.lower()
    return {key: sum(len(re.findall(p, lowered)) for p in info["patterns"]) for key, info in CLAUSE_CATALOG.items()}


def keyword_clause_scores(text: str) -> dict[str, int]:
    """Number of distinct catalog patterns matched for each clause type."""
    lowered = text.lower()
    return {key: sum(1 for p in info["patterns"] if re.search(p, lowered)) for key, info in CLAUSE_CATALOG.items()}


# ---------------------------------------------------------------------------
# Lazy resources: embedding model and ChromaDB collection
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(CONFIG["embedding_model"])


@lru_cache(maxsize=1)
def get_collection():
    client = chromadb.PersistentClient(path=str(CONFIG["chroma_db_path"]))
    return client.get_collection(CONFIG["collection_name"])


def embed(texts: list[str]) -> list[list[float]]:
    return get_embedding_model().encode(texts, normalize_embeddings=True).tolist()


@lru_cache(maxsize=1)
def clause_description_embeddings() -> dict[str, list[float]]:
    keys = CLAUSE_TYPES
    vectors = embed([f"{CLAUSE_CATALOG[k]['label']} clause: {CLAUSE_CATALOG[k]['description']}" for k in keys])
    return dict(zip(keys, vectors))


def _all_chunks() -> list[dict[str, Any]]:
    data = get_collection().get(include=["documents", "metadatas", "embeddings"])
    chunks = [{"id": i, "text": d, "embedding": list(e), **m}
              for i, d, m, e in zip(data["ids"], data["documents"], data["metadatas"], data["embeddings"])]
    return sorted(chunks, key=lambda c: (c["source"], c.get("page", 0), c.get("chunk_index", 0)))


def list_document_names() -> list[str]:
    return sorted({c["source"] for c in _all_chunks()})


def resolve_document(name: str | None) -> str | None:
    """Resolve a partial or case-insensitive document reference to a stored file name."""
    if not name:
        return None
    docs = list_document_names()
    wanted = name.strip().lower()
    for doc in docs:
        if doc.lower() == wanted or Path(doc).stem.lower() == wanted:
            return doc
    tokens = [t for t in re.split(r"[\s_\-.]+", wanted) if len(t) > 2]
    scored = [(sum(t in doc.lower() for t in tokens), doc) for doc in docs]
    scored = [s for s in scored if s[0] > 0]
    if scored:
        return max(scored)[1]
    raise ValueError(f"Unknown document '{name}'. Available documents: {', '.join(docs)}")


def _clean_query(query: str) -> str:
    query = (query or "").strip()
    if not query:
        raise ValueError("Query must not be empty.")
    if len(query) > CONFIG["max_query_length"]:
        raise ValueError(f"Query exceeds the maximum length of {CONFIG['max_query_length']} characters.")
    return query


def _clamp_top_k(top_k: int | None) -> int:
    return max(1, min(int(top_k or CONFIG["default_top_k"]), CONFIG["max_top_k"]))


def _citation(meta: dict[str, Any]) -> str:
    return f"[{meta['source']}, p. {meta['page']}]"


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------
def write_audit(entry: dict[str, Any]) -> None:
    path = Path(CONFIG["audit_log_path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), **entry}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")


def audited(channel: str) -> Callable:
    """Decorator that records every call (arguments, status, latency) in the audit log."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            status, error = "success", None
            try:
                return func(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - recorded and re-raised
                status, error = "error", str(exc)
                raise
            finally:
                write_audit({
                    "channel": channel, "operation": func.__name__, "arguments": kwargs or list(args),
                    "status": status, "error": error,
                    "latency_ms": round((time.perf_counter() - start) * 1000, 2),
                })

        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# Core contract-analysis logic (shared by MCP tools and REST endpoints)
# ---------------------------------------------------------------------------
def core_server_status() -> dict[str, Any]:
    try:
        collection = get_collection()
        docs = list_document_names()
        return {
            "status": "ok", "server": CONFIG["server_name"], "version": CONFIG["server_version"],
            "collection": CONFIG["collection_name"], "chunk_count": collection.count(),
            "document_count": len(docs), "embedding_model": CONFIG["embedding_model"],
            "clause_types": CLAUSE_TYPES,
        }
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "detail": f"Knowledge base unavailable: {exc}"}


def core_list_contracts() -> list[dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for c in _all_chunks():
        doc = summary.setdefault(c["source"], {"document": c["source"], "file_type": c.get("file_type"),
                                               "pages": set(), "chunks": 0})
        doc["pages"].add(c.get("page"))
        doc["chunks"] += 1
    return [{**d, "pages": len(d["pages"])} for d in summary.values()]


def core_search_contracts(query: str, top_k: int | None = None, document: str | None = None) -> dict[str, Any]:
    query = _clean_query(query)
    top_k = _clamp_top_k(top_k)
    source = resolve_document(document) if document else None
    kwargs: dict[str, Any] = {"query_embeddings": embed([query]), "n_results": top_k,
                              "include": ["documents", "metadatas", "distances"]}
    if source:
        kwargs["where"] = {"source": source}
    res = get_collection().query(**kwargs)
    results = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        results.append({"text": text, "source": meta["source"], "page": meta["page"],
                        "file_type": meta.get("file_type"), "similarity": round(1 - dist, 4),
                        "citation": _citation(meta)})
    return {"query": query, "document_filter": source, "results": results}


def core_classify_clause(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if not text:
        raise ValueError("Text must not be empty.")
    text = text[:4000]
    keyword = keyword_clause_scores(text)
    vec = embed([text])[0]
    semantic = {k: round(sum(a * b for a, b in zip(vec, v)), 4) for k, v in clause_description_embeddings().items()}
    max_kw = max(keyword.values()) or 1
    combined = {k: round(0.6 * semantic[k] + 0.4 * keyword[k] / max_kw, 4) for k in CLAUSE_TYPES}
    ranked = sorted(combined.items(), key=lambda kv: kv[1], reverse=True)
    best, score = ranked[0]
    return {
        "clause_type": best, "label": CLAUSE_CATALOG[best]["label"], "confidence": score,
        "ranking": [{"clause_type": k, "score": s, "keyword_hits": keyword[k], "semantic": semantic[k]}
                    for k, s in ranked[:4]],
    }


def _clause_evidence(clause_type: str, source: str | None = None, top_k: int = 3) -> list[dict[str, Any]]:
    """Chunks for a clause type ranked by keyword hits and semantic similarity to the clause description."""
    chunks = [c for c in _all_chunks() if source is None or c["source"] == source]
    if not chunks:
        return []
    target = clause_description_embeddings()[clause_type]
    scored = []
    for chunk in chunks:
        vec = chunk["embedding"]
        hits = keyword_clause_occurrences(chunk["text"])[clause_type]
        if hits < MIN_PATTERN_HITS:
            continue
        semantic = sum(a * b for a, b in zip(vec, target))
        scored.append({"text": chunk["text"], "source": chunk["source"], "page": chunk["page"],
                       "keyword_hits": hits, "similarity": round(semantic, 4),
                       "score": round(semantic + 0.02 * min(hits, 5), 4), "citation": _citation(chunk)})
    return sorted(scored, key=lambda s: s["score"], reverse=True)[:top_k]


def _require_clause_type(clause_type: str) -> str:
    key = normalize_clause_type(clause_type)
    if key is None:
        raise ValueError(f"Unknown clause type '{clause_type}'. Supported types: {', '.join(CLAUSE_TYPES)}")
    return key


def core_find_clause_by_type(clause_type: str, document: str | None = None, top_k: int = 3) -> dict[str, Any]:
    key = _require_clause_type(clause_type)
    source = resolve_document(document) if document else None
    evidence = _clause_evidence(key, source, _clamp_top_k(top_k))
    return {"clause_type": key, "label": CLAUSE_CATALOG[key]["label"], "document_filter": source,
            "found": bool(evidence), "results": evidence}


def core_compare_clause(clause_type: str, documents: list[str] | None = None) -> dict[str, Any]:
    key = _require_clause_type(clause_type)
    sources = [resolve_document(d) for d in documents] if documents else list_document_names()
    comparison = []
    for source in sources:
        evidence = _clause_evidence(key, source, top_k=2)
        comparison.append({
            "document": source, "present": bool(evidence),
            "evidence": evidence if evidence else [],
            "note": None if evidence else f"No {CLAUSE_CATALOG[key]['label']} clause found in this document.",
        })
    return {"clause_type": key, "label": CLAUSE_CATALOG[key]["label"], "comparison": comparison,
            "disclaimer": LEGAL_DISCLAIMER}


def core_detect_missing_clauses(document: str) -> dict[str, Any]:
    source = resolve_document(document)
    if source is None:
        raise ValueError("A document name is required.")
    present, missing = {}, []
    for key in CLAUSE_TYPES:
        evidence = _clause_evidence(key, source, top_k=1)
        if evidence:
            present[key] = evidence[0]["citation"]
        else:
            missing.append(key)
    return {"document": source, "present_clauses": present, "missing_clauses": missing,
            "coverage": f"{len(present)}/{len(CLAUSE_TYPES)}", "disclaimer": LEGAL_DISCLAIMER}


_MISSING_SEVERITY = {"liability": "high", "indemnification": "medium", "dispute_resolution": "medium",
                     "termination": "high", "confidentiality": "medium", "payment": "low",
                     "intellectual_property": "medium", "renewal": "low"}


def core_screen_risks(document: str) -> dict[str, Any]:
    source = resolve_document(document)
    if source is None:
        raise ValueError("A document name is required.")
    indicators: list[dict[str, Any]] = []

    def add(severity: str, clause: str, finding: str, ev: dict[str, Any] | None = None) -> None:
        indicators.append({"severity": severity, "clause_type": clause, "finding": finding,
                           "citation": ev["citation"] if ev else None,
                           "evidence": ev["text"][:300] if ev else None})

    evidence = {k: _clause_evidence(k, source, top_k=3) for k in CLAUSE_TYPES}
    for key, ev in evidence.items():
        if not ev:
            add(_MISSING_SEVERITY[key], key, f"No {CLAUSE_CATALOG[key]['label']} clause was found.")

    def scan(clause: str, pattern: str) -> tuple[re.Match | None, dict[str, Any] | None]:
        for ev in evidence[clause]:
            match = re.search(pattern, ev["text"], flags=re.IGNORECASE)
            if match:
                return match, ev
        return None, None

    m, ev = scan("liability", r"liability[^.]*\bis not limited\b|\bunlimited liability\b")
    if m:
        add("high", "liability", "One party's liability is uncapped.", ev)
    m, ev = scan("liability", r"not exceed[^.]*\(\s*(\d+)\s*\) months")
    if m and int(m.group(1)) < 12:
        add("medium", "liability", f"Liability cap is based on only {m.group(1)} months of fees.", ev)
    m, ev = scan("renewal", r"automatically renew")
    if m:
        notice = re.search(r"(?:non-renewal|not to renew)[^.]*?\((\d+)\) days", ev["text"], flags=re.IGNORECASE)
        add("medium", "renewal", "Agreement renews automatically"
            + (f"; non-renewal notice of {notice.group(1)} days is required." if notice else "."), ev)
    m, ev = scan("renewal", r"increase[^.]*\((\d+)%\)|by up to [a-z ]*\((\d+)%\)")
    if m:
        add("low", "renewal", "Supplier may increase fees on renewal.", ev)
    m, ev = scan("payment", r"\(\s*(\d+(?:\.\d+)?)%\s*\) per month")
    if m and float(m.group(1)) >= 1.5:
        add("medium", "payment", f"Late payment interest of {m.group(1)}% per month is high.", ev)
    m, ev = scan("payment", r"non-refundable|no fees paid shall be refunded")
    if m:
        add("low", "payment", "Fees are non-refundable.", ev)
    m, ev = scan("payment", r"\bsuspend\b")
    if m:
        add("low", "payment", "Supplier may suspend service for late payment.", ev)
    if evidence["indemnification"]:
        text = " ".join(e["text"] for e in evidence["indemnification"])
        indemnitors = set(re.findall(r"the (\w+) shall (?:defend, )?indemnify", text, flags=re.IGNORECASE))
        if len(indemnitors) == 1:
            add("medium", "indemnification",
                f"Indemnification appears one-sided (only the {indemnitors.pop()} indemnifies).",
                evidence["indemnification"][0])
    m, ev = scan("termination", r"may terminate this agreement only at the end")
    if m:
        add("medium", "termination", "Termination rights are asymmetric between the parties.", ev)
    m, ev = scan("termination", r"giving (?:[a-z\-]+ )?\((\d+)\) days'? written notice|on (?:[a-z\-]+ )?\((\d+)\) days")
    if m:
        days = int(next(g for g in m.groups() if g))
        if days <= 15:
            add("low", "termination", f"Agreement can be terminated on short notice ({days} days).", ev)
    m, ev = scan("confidentiality", r"continues indefinitely|perpetual")
    if m:
        add("low", "confidentiality", "Confidentiality obligations are indefinite for some information.", ev)

    order = {"high": 0, "medium": 1, "low": 2}
    indicators.sort(key=lambda i: order[i["severity"]])
    counts = {s: sum(i["severity"] == s for i in indicators) for s in order}
    level = "high" if counts["high"] else "medium" if counts["medium"] >= 2 else "low"
    return {"document": source, "overall_risk": level, "counts": counts, "indicators": indicators,
            "disclaimer": LEGAL_DISCLAIMER}


def core_prepare_contract_summary(document: str) -> dict[str, Any]:
    source = resolve_document(document)
    if source is None:
        raise ValueError("A document name is required.")
    chunks = [c for c in _all_chunks() if c["source"] == source]
    sections = {}
    for key in CLAUSE_TYPES:
        ev = _clause_evidence(key, source, top_k=1)
        sections[key] = {"present": bool(ev), "citation": ev[0]["citation"] if ev else None,
                         "excerpt": ev[0]["text"][:600] if ev else None}
    return {
        "document": source, "file_type": chunks[0].get("file_type") if chunks else None,
        "pages": len({c["page"] for c in chunks}), "opening_text": chunks[0]["text"][:800] if chunks else "",
        "clause_sections": sections,
        "instructions": "Summarize the contract using only these excerpts and cite [document, p. N] for every point.",
        "disclaimer": LEGAL_DISCLAIMER,
    }


def core_get_document(document: str) -> dict[str, Any]:
    source = resolve_document(document)
    pages: dict[int, list[str]] = {}
    for c in _all_chunks():
        if c["source"] == source:
            pages.setdefault(c["page"], []).append(c["text"])
    return {"document": source, "pages": [{"page": p, "text": " ".join(t)} for p, t in sorted(pages.items())]}


# ---------------------------------------------------------------------------
# FastMCP server: tools, resources and prompts
# ---------------------------------------------------------------------------
mcp = FastMCP(
    name=CONFIG["server_name"],
    instructions=("Tools for finding, comparing and screening clauses in a contract collection. Every result "
                  "includes the source document and page; cite them. Results are not legal advice."),
)

TopK = Annotated[int, Field(ge=1, le=CONFIG["max_top_k"], description="Number of results to return")]
QueryText = Annotated[str, Field(min_length=1, max_length=CONFIG["max_query_length"])]


@mcp.tool
@audited("mcp")
def server_status() -> dict:
    """Return the health of the contract knowledge base (collection, chunk and document counts)."""
    return core_server_status()


@mcp.tool
@audited("mcp")
def list_contracts() -> list[dict]:
    """List the contract documents available in the knowledge base with pages and chunk counts."""
    return core_list_contracts()


@mcp.tool
@audited("mcp")
def search_contracts(query: QueryText, top_k: TopK = 5, document: str | None = None) -> dict:
    """Semantic search over contract clauses. Optionally restrict to one document. Returns text with citations."""
    return core_search_contracts(query=query, top_k=top_k, document=document)


@mcp.tool
@audited("mcp")
def classify_clause(text: Annotated[str, Field(min_length=1, max_length=4000)]) -> dict:
    """Classify a clause text into one of the supported clause types."""
    return core_classify_clause(text=text)


@mcp.tool
@audited("mcp")
def find_clause_by_type(clause_type: str, document: str | None = None, top_k: TopK = 3) -> dict:
    """Find clauses of a given type (payment, confidentiality, intellectual_property, termination, liability,
    renewal, indemnification, dispute_resolution), optionally within one document."""
    return core_find_clause_by_type(clause_type=clause_type, document=document, top_k=top_k)


@mcp.tool
@audited("mcp")
def compare_clause(clause_type: str, documents: list[str] | None = None) -> dict:
    """Compare one clause type across several contracts (all contracts when documents is omitted)."""
    return core_compare_clause(clause_type=clause_type, documents=documents)


@mcp.tool
@audited("mcp")
def detect_missing_clauses(document: str) -> dict:
    """Report which of the eight standard clause types are present or missing in a contract."""
    return core_detect_missing_clauses(document=document)


@mcp.tool
@audited("mcp")
def screen_risks(document: str) -> dict:
    """Preliminary rule-based risk screening of a contract, with severity, finding and citation."""
    return core_screen_risks(document=document)


@mcp.tool
@audited("mcp")
def prepare_contract_summary(document: str) -> dict:
    """Collect cited excerpts for each clause type of a contract so that a model can write a summary."""
    return core_prepare_contract_summary(document=document)


@mcp.resource("contracts://documents", mime_type="application/json")
def documents_resource() -> str:
    """The list of contract documents in the knowledge base."""
    return json.dumps(core_list_contracts(), indent=2)


@mcp.resource("contracts://clause-catalog", mime_type="application/json")
def clause_catalog_resource() -> str:
    """The clause catalog: supported clause types, descriptions and aliases."""
    return json.dumps({k: {"label": v["label"], "description": v["description"], "aliases": v["aliases"]}
                       for k, v in CLAUSE_CATALOG.items()}, indent=2)


@mcp.resource("contracts://document/{name}", mime_type="application/json")
def document_resource(name: str) -> str:
    """The full text of one contract document, grouped by page."""
    return json.dumps(core_get_document(name), indent=2)


@mcp.prompt
def analyze_contract(document: str) -> str:
    """Prompt template for a full analysis of one contract."""
    return (f"Analyze the contract '{document}'. Use prepare_contract_summary, detect_missing_clauses and "
            "screen_risks. Report: (1) a short summary, (2) present and missing clauses, (3) risk indicators by "
            "severity. Cite [document, p. N] for every statement, answer only from tool results, and end with "
            f"this disclaimer: {LEGAL_DISCLAIMER}")


@mcp.prompt
def compare_contracts(clause_type: str) -> str:
    """Prompt template to compare one clause type across all contracts."""
    return (f"Compare the {clause_type} clause across all contracts using compare_clause. Present a table with "
            "one row per document (present?, key terms, citation) and highlight the most and least favourable "
            f"terms. Do not invent terms that are not in the evidence. End with: {LEGAL_DISCLAIMER}")


@mcp.prompt
def clause_question(question: str) -> str:
    """Prompt template for answering a question about contract clauses."""
    return (f"Answer the question: '{question}'. Use search_contracts or find_clause_by_type to retrieve evidence. "
            "Cite [document, p. N] for every claim. If the evidence does not answer the question, say that the "
            f"contracts do not contain enough information. End with: {LEGAL_DISCLAIMER}")


# ---------------------------------------------------------------------------
# FastAPI application (REST endpoints) with the MCP server mounted at /mcp
# ---------------------------------------------------------------------------
mcp_app = mcp.http_app(path="/mcp")
app = FastAPI(title="AI Contract Clause Finder API", version=CONFIG["server_version"], lifespan=mcp_app.lifespan,
              description="REST endpoints for contract clause search and analysis. MCP endpoint: /mcp")


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=CONFIG["max_query_length"])
    top_k: int = Field(CONFIG["default_top_k"], ge=1, le=CONFIG["max_top_k"])
    document: str | None = None


class CompareRequest(BaseModel):
    clause_type: str
    documents: list[str] | None = None


class DocumentRequest(BaseModel):
    document: str = Field(..., min_length=1, max_length=200)


def _run(func: Callable, **kwargs):
    try:
        return audited("api")(func)(**kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Internal error: {exc}") from exc


@app.get("/health")
def health() -> dict:
    status = core_server_status()
    if status.get("status") != "ok":
        raise HTTPException(status_code=503, detail=status.get("detail"))
    return status


@app.get("/contracts")
def contracts() -> list[dict]:
    return _run(core_list_contracts)


@app.post("/search")
def search(req: SearchRequest) -> dict:
    return _run(core_search_contracts, query=req.query, top_k=req.top_k, document=req.document)


@app.get("/clauses/{clause_type}")
def clause_lookup(clause_type: str, document: str | None = None, top_k: int = 3) -> dict:
    return _run(core_find_clause_by_type, clause_type=clause_type, document=document, top_k=top_k)


@app.post("/compare")
def compare(req: CompareRequest) -> dict:
    return _run(core_compare_clause, clause_type=req.clause_type, documents=req.documents)


@app.post("/missing-clauses")
def missing_clauses(req: DocumentRequest) -> dict:
    return _run(core_detect_missing_clauses, document=req.document)


@app.post("/risk-analysis")
def risk_analysis(req: DocumentRequest) -> dict:
    return _run(core_screen_risks, document=req.document)


@app.post("/summary-context")
def summary_context(req: DocumentRequest) -> dict:
    return _run(core_prepare_contract_summary, document=req.document)


# Mounted last so that the REST routes above take precedence; MCP is served at /mcp.
app.mount("/", mcp_app)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
