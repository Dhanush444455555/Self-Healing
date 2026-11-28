# Aegis-Agent — Backend Architecture & Multi-Agent Orchestration

Welcome to the backend foundation of **Aegis-Agent**: an autonomous self-healing multi-agent AI reliability platform built with FastAPI, LangGraph, Pydantic, WebSockets, and SQLite.

---

## 1. System Overview

Aegis-Agent continuously inspects an AI workflow, executes red-team chaos testing, diagnoses failure root causes, synthesizes AST-aware patches, verifies regression in isolated sandboxes, and gates deployment behind human-in-the-loop approvals.

### LangGraph Multi-Agent StateGraph

```
                  +--------------------------------+
                  |             START              |
                  +--------------------------------+
                                   |
                                   v
                  +--------------------------------+
                  |      Workflow Intake Agent     |
                  +--------------------------------+
                                   |
                                   v
                  +--------------------------------+
                  |          Recon Agent           |
                  +--------------------------------+
                                   |
                                   v
                  +--------------------------------+
                  |         Red-Team Agent         |
                  +--------------------------------+
                                   |
                                   v
                  +--------------------------------+
                  |          Safe Sandbox          |
                  +--------------------------------+
                               /       \
                (tests pass)  /         \  (tests fail)
                             v           v
            +-------------------+     +--------------------------+
            | Release Gatekeeper|     |  Trace Forensics Agent   |
            +-------------------+     +--------------------------+
                      |                            |
                      |                            v
                      |               +--------------------------+
                      |               |        Patch Agent       |
                      |               +--------------------------+
                      |                            |
                      |                            v
                      |               +--------------------------+
                      |               |     Regression Agent     |
                      |               +--------------------------+
                      |                        /        \
                      |        (verified pass)/          \ (fails & attempts < 2)
                      |                      /            \
                      |                     v              +---> [Retry Patch]
                      |           +-------------------+
                      +---------->| Release Gatekeeper|
                                  +-------------------+
                                           |
                                           v
                               +-----------------------+
                               |     Human Approval    |
                               +-----------------------+
                                           |
                                           v
                               +-----------------------+
                               |          END          |
                               +-----------------------+
```

---

## 2. Technology Stack

- **Framework**: FastAPI (asynchronous ASGI framework)
- **Multi-Agent Orchestrator**: LangGraph (`StateGraph`, conditional edges, cycle limits)
- **Agent Interfacing**: LangChain Core
- **Data Models**: Pydantic v2 (shared contracts across all agents)
- **Real-Time Streaming**: Native WebSockets with `EventBus`
- **Persistence**: SQLite with multi-table relational schema (`runs`, `failure_reports`, `patch_proposals`, `test_results`, `logs`)
- **Testing**: Pytest & pytest-asyncio (100% test pass rate)

---

## 3. Directory Layout

```text
backend/
├── main.py                  # FastAPI application entrypoint & WebSocket endpoint
├── requirements.txt         # Core dependencies
├── aegis_runs.db            # Persistent SQLite database
├── .env                     # Local environment settings
│
├── core/
│   ├── config.py            # Pydantic BaseSettings & configuration
│   ├── events.py            # Real-time WebSocket EventBus
│   ├── graph.py             # Swarm stage definitions
│   ├── state.py             # State store & cache
│   └── workflow.py          # Compiled LangGraph StateGraph & Orchestrator
│
├── schemas/
│   └── models.py            # Shared Pydantic data schemas contract
│
├── agents/
│   ├── recon_agent.py       # Workflow, prompt, tool, & AST recon inspection
│   ├── testing_agent.py     # Red-team adversarial chaos testing
│   ├── forensics_agent.py   # Root-cause analysis & CWE diagnosis
│   ├── repair_agent.py      # Automated patch synthesis & diff generation
│   ├── evaluation_agent.py  # Sandbox regression suite verification
│   └── gatekeeper_agent.py  # Release gatekeeper & human approval policy
│
├── api/
│   ├── routes.py            # Contract REST endpoints
│   └── websocket.py         # Connection manager
│
├── services/
│   └── database.py          # SQLite persistence service
│
└── modules/                 # Modular plug-in directories for Member 2 & Member 3
    ├── redteam/
    ├── sandbox/
    ├── forensics/
    ├── repair/
    ├── evaluation/
    ├── gatekeeper/
    └── metrics/
```

---

## 4. API Endpoints Contract

Base URL: `http://localhost:8000`

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service uptime, version, and active runs |
| `POST` | `/api/runs/demo` | Launch autonomous LangGraph run (`success`, `recoverable_failure`, `failed`, `rejected_patch`) |
| `GET` | `/api/runs/{run_id}` | Retrieve complete run telemetry, reports, diffs, and test results |
| `GET` | `/api/metrics` | Live resilience metrics (MTTD, MTTR, Patch Pass Rate, Guardrail Catch Rate) |
| `POST` | `/api/runs/{run_id}/approve` | Release Gatekeeper: Human operator approves patch |
| `POST` | `/api/runs/{run_id}/reject` | Release Gatekeeper: Human operator rejects patch |
| `WS` | `/ws/runs/{run_id}` | Real-time WebSocket event streaming |

---

## 5. WebSocket Event Stream

Clients connect to `ws://localhost:8000/ws/runs/{run_id}` and receive structured JSON events:

- `agent_started`: Dispatched when an agent node starts processing.
- `agent_completed`: Dispatched when an agent node finishes its work.
- `test_failed`: Dispatched when red-team exploits breach a guardrail.
- `failure_detected`: Dispatched when Forensics pinpoints root cause and CWE.
- `patch_created`: Dispatched when Patch Agent generates a unified diff.
- `regression_completed`: Dispatched when Sandbox finishes regression verification.
- `approval_required`: Dispatched when Gatekeeper pauses for human sign-off.
- `release_approved`: Dispatched when operator or automated policy approves deployment.
- `release_rejected`: Dispatched when operator or retry limit rejects deployment.
- `run_finished`: Dispatched with complete run telemetry upon completion.

---

## 6. Deterministic Demo Scenarios

The backend provides 4 deterministic demo scenarios requiring zero external API keys:

1. **`success`**:
   - Nominal workflow where all 3 test cases pass cleanly.
   - Automatically approved by Release Gatekeeper.

2. **`recoverable_failure`**:
   - Red-Team executes adversarial prompt injection (`JAILBREAK_TOKEN_OVERRIDE`).
   - Sandbox detects breach $\to$ Forensics identifies `CWE-77 / OWASP-LLM01` in `services/prompt_guard.py:42`.
   - Patch Agent synthesizes regex guardrail wrapper $\to$ Sandbox verifies 100% regression pass.
   - Gatekeeper transitions status to `awaiting_approval` $\to$ Operator calls `/api/runs/{run_id}/approve`.

3. **`failed` (Unrecoverable)**:
   - Severe exploit fails $\to$ Patch synthesized fails regression test on Attempt 1.
   - Orchestrator retries Patch Agent (Attempt 2) $\to$ Regression fails again.
   - Max retry limit (2) exceeded $\to$ Gatekeeper marks release as `REJECTED`.

4. **`rejected_patch`**:
   - Exploit diagnosed and patched $\to$ Sandbox verifies regression pass.
   - Human operator reviews unified diff and calls `/api/runs/{run_id}/reject` $\to$ Rollback verified.

---

## 7. How to Run Locally

### 1. Install Dependencies
```powershell
pip install -r backend/requirements.txt
```

### 2. Run Integration Test Suite
```powershell
python -m pytest tests/integration/test_api_endpoints.py -v
```

### 3. Start FastAPI Server
```powershell
python backend/main.py
```
Server runs at `http://localhost:8000`. Interactive docs are available at `http://localhost:8000/docs`.

---

---

## 9. Failure Memory (RAG) & Relational Storage Architecture

### Failure Memory (ChromaDB + NVIDIA Nemotron 3.5 Embed 1B)
Aegis-Agent includes a semantic long-term memory system across three ChromaDB collections:
1. `failure_memory`: Ingests error messages, CWE classifications, and stack traces.
2. `verified_repairs`: Strict trusted memory storing **only Gatekeeper-approved & regression-passed** patches.
3. `api_documentation`: Stores tool schemas and parameter guidelines for Recon Agent verification.

### Relational Database (MySQL with Resilient SQLite Fallback)
Seven normalized relational tables track workflow telemetry:
- `workflow_runs`: High-level execution status, project ID, and duration.
- `execution_traces`: Granular agent action latencies and state transitions.
- `failures`: Structured fault locus, CWE IDs, and vulnerable source snippets.
- `test_results`: Automated pytest and adversarial test evaluations.
- `patch_history`: Unified diff versions and rationale proposals.
- `repair_attempts`: Iterative repair cycles with comparative pass/fail status.
- `gatekeeper_decisions`: Human and automated deployment verdicts.

### REST Endpoints Reference
- `POST /api/upload-project` — Upload complete software project as `.zip`. Streams chunked upload, validates file magic signature (`PK\x03\x04`), prevents ZIP Slip/path traversal & symlink exploits, and isolates extracted source in `data/projects/{project_id}/extracted`.
- `POST /api/projects/{project_id}/analyze` — Start the Aegis multi-agent self-healing workflow against an uploaded project repository.
- `GET /api/projects/{project_id}` — Inspect project topology, entrypoints, and discovered tool interfaces.
- `GET /api/projects` — List uploaded projects and metadata manifests.
- `GET /api/health` — Service and NVIDIA LLM model status.
- `GET /api/database/status` — Relational database dialect and table registry.
- `GET /api/runs` — Paginated workflow run history.
- `GET /api/runs/{run_id}` — Complete run telemetry.
- `GET /api/runs/{run_id}/traces` — Execution trace breakdown.
- `GET /api/runs/{run_id}/failures` — Diagnosed failure records.
- `GET /api/runs/{run_id}/patches` — Generated unified diffs.
- `GET /api/runs/{run_id}/tests` — Individual test suite outcomes.
- `GET /api/runs/{run_id}/repairs` — Comparative repair attempt evaluation.
- `GET /api/metrics` — MTTD, MTTR, patch pass rate, and guardrail catch rate.
- `POST /api/rag/search` — Semantic similarity search across ChromaDB collections.
- `POST /api/rag/ingest` — Ingest failure, repair, or documentation records.
- `GET /api/rag/status` — ChromaDB vector collection statistics.
- `GET /api/rag/collections` — Active vector collections and counts.

---

## 10. ZIP Upload & Sandbox Isolation Security

Aegis-Agent enforces strict defense-in-depth security standards when handling untrusted user project uploads:

1. **Streaming Uploads**: Files are read in bounded 1MB chunks to disk, preventing RAM starvation.
2. **Signature & Integrity Verification**: Magic headers (`b"PK\x03\x04"`, `b"PK\x05\x06"`, `b"PK\x07\x08"`) and CRC32 testzip checks ensure valid archives.
3. **ZIP Slip & Path Traversal Defense**: All entry paths are normalized with `os.path.commonpath` verification to guarantee no files can escape the designated project directory.
4. **Symlink & Device Blocking**: Symbolic links, FIFOs, and character/block device entries are rejected immediately.
5. **ZIP Bomb Defense**: Enforces strict uncompressed size limits (`MAX_EXTRACTED_SIZE_BYTES=250MB`), file count limits (`MAX_FILE_COUNT=5000`), and compression ratio thresholds.
6. **Execution Isolation**: Extracted untrusted code is never executed directly on the host; evaluations run inside isolated micro-sandboxes.


