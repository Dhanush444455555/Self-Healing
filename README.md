# Aegis-Agent: Self-Healing Multi-Agent Workflow and Sandbox QA Swarm

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-FF4F00?style=for-the-badge)](https://langchain-ai.github.io/langgraph/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://pydantic.dev)
[![WebSockets](https://img.shields.io/badge/WebSockets-Real--Time-010101?style=for-the-badge&logo=socketdotio&logoColor=white)](https://websockets.readthedocs.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Persistent-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)

**Aegis-Agent** is an autonomous self-healing multi-agent resilience platform designed for mission-critical AI workflows. It continuously audits dependency topology, executes adversarial red-team chaos attacks, analyzes failure root causes via execution trace forensics, synthesizes AST-aware guardrail patches, verifies zero-regression in isolated sandboxes, and gates production deployment behind human-in-the-loop approval.

---

## 🏛️ System Architecture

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

## 👥 4-Member Team Structure & Responsibilities

| Role | Branch | Responsibilities | Assigned Folders |
|---|---|---|---|
| **Member 1: Backend Orchestration** | `member-1/backend-orchestration` | LangGraph StateGraph, FastAPI REST API, WebSocket EventBus, Pydantic schemas, SQLite persistence | `backend/core/`, `backend/api/`, `backend/schemas/`, `backend/main.py`, `contracts/`, `tests/integration/` |
| **Member 2: Security Testing** | `member-2/security-testing` | Adversarial prompt injections, jailbreaks, fault injection, local sandbox isolation, red-team test suite | `backend/modules/redteam/`, `backend/modules/sandbox/`, `tests/security/` |
| **Member 3: Self-Healing** | `member-3/self-healing` | Trace forensics, error classification, AST patch synthesis, git rollback, regression evaluation, release gate | `backend/modules/forensics/`, `backend/modules/repair/`, `backend/modules/gatekeeper/`, `tests/self_healing/` |
| **Member 4: 3D Frontend** | `member-4/3d-frontend` | Break-and-Heal dashboard, 3D swarm neural mesh visualization, live metrics, diff viewer, human approval UI | `frontend/` |

---

## 📊 Live Metrics Demonstrated

- **MTTD (Mean Time to Detect)**: Real-time telemetry on threat recognition and sandbox failure detection latency in milliseconds.
- **MTTR (Mean Time to Remediate)**: Elapsed time from exploit detection through forensics diagnosis, patch generation, and regression verification.
- **Patch Pass Rate**: Percentage of synthesized AST patches that successfully pass regression suites without breaking nominal behavior.
- **Guardrail Catch Rate**: Percentage of adversarial jailbreak and injection payloads intercepted and neutralized before/after healing.

---

## 🔌 Shared Project API Contract

Backend Base URL: `http://localhost:8000`

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Service health status, version, uptime, and active swarm runs |
| `POST` | `/api/runs/demo` | Trigger autonomous multi-agent QA run (`success`, `recoverable_failure`, `failed`, `rejected_patch`) |
| `GET` | `/api/runs/{run_id}` | Retrieve comprehensive run telemetry, recon AST data, failure report, patch diffs, and logs |
| `GET` | `/api/metrics` | Retrieve live aggregated resilience metrics (MTTD, MTTR, pass rate, catch rate) |
| `POST` | `/api/runs/{run_id}/approve` | Release Gatekeeper: Human operator approves verified patch for deployment |
| `POST` | `/api/runs/{run_id}/reject` | Release Gatekeeper: Human operator rejects patch proposal and verifies rollback |
| `WS` | `/ws/runs/{run_id}` | Real-time WebSocket event streaming for live UI rendering |

### Real-Time WebSocket Events
- `agent_started`: Dispatched when an agent node begins execution.
- `agent_completed`: Dispatched when an agent node completes its phase.
- `test_failed`: Dispatched when adversarial payloads breach existing guardrails.
- `failure_detected`: Dispatched when Forensics identifies the root cause and CWE taxonomy.
- `patch_created`: Dispatched with unified diff when Patch Agent synthesizes a fix.
- `regression_completed`: Dispatched when Sandbox verifies 0 regressions in isolated execution.
- `approval_required`: Dispatched when Gatekeeper pauses for human review.
- `release_approved` / `release_rejected`: Dispatched when approval decision is finalized.
- `run_finished`: Dispatched with complete run telemetry upon completion.

---

## 🎯 4 Deterministic Demo Scenarios

Zero external LLM API keys required for full evaluation:

1. **`success` (Nominal Path)**:
   - Nominal inputs pass all tests without vulnerability.
   - Automatically promoted and approved by Release Gatekeeper.

2. **`recoverable_failure` (Standard Break-and-Heal)**:
   - Adversarial prompt injection overrides delimiter (`JAILBREAK_TOKEN_OVERRIDE`).
   - Forensics diagnoses `CWE-77 / OWASP-LLM01` at `services/prompt_guard.py:42`.
   - Patch Agent synthesizes AST regex boundary wrapper.
   - Sandbox confirms 100% regression test pass and exploit neutralization.
   - Release Gatekeeper pauses for human operator approval (`POST /api/runs/{run_id}/approve`).

3. **`failed` (Unrecoverable / Retry Limit)**:
   - Severe exploit fails sandbox regression on Attempt 1.
   - Orchestrator triggers retry loop for Attempt 2.
   - Max retry limit (2) reached $\to$ Release Gatekeeper safely rejects deployment.

4. **`rejected_patch` (Operator Rollback)**:
   - Patch synthesized and verified in sandbox.
   - Human operator reviews diff and issues manual rejection (`POST /api/runs/{run_id}/reject`).
   - Safe rollback verified and archived.

---

## 🚀 Quickstart

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ & npm 9+ (for frontend)

### 2. Backend Setup
```bash
# Clone the repository
git clone https://github.com/Dhanush444455555/Self-Healing.git
cd Self-Healing

# Install Python dependencies
pip install -r backend/requirements.txt

# Run the FastAPI server
python backend/main.py
```
- API Base: `http://localhost:8000`
- Interactive Swagger Documentation: `http://localhost:8000/docs`
- Interactive ReDoc: `http://localhost:8000/redoc`

### 3. Running All Test Suites
```bash
# Run all integration, security, and self-healing tests
python -m pytest tests/ -v
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
- Dashboard runs at: `http://localhost:5173`

---

## 📁 Repository Structure

```text
Aegis-Agent/
│
├── backend/
│   ├── main.py                     # FastAPI entrypoint & WebSocket handler
│   ├── requirements.txt            # Python dependencies
│   ├── README.md                   # Backend architecture documentation
│   ├── .env                        # Local environment settings
│   │
│   ├── core/
│   │   ├── config.py               # Settings configuration
│   │   ├── events.py               # WebSocket EventBus
│   │   ├── graph.py                # Swarm stage definitions
│   │   ├── state.py                # State cache
│   │   └── workflow.py             # Compiled LangGraph StateGraph & engine
│   │
│   ├── schemas/
│   │   └── models.py               # Shared Pydantic data schemas
│   │
│   ├── agents/
│   │   ├── recon_agent.py          # Reconnaissance & AST inspection
│   │   ├── testing_agent.py        # Red-Team testing agent
│   │   ├── forensics_agent.py      # Trace forensics agent
│   │   ├── repair_agent.py         # Patch synthesis agent
│   │   ├── evaluation_agent.py     # Sandbox regression agent
│   │   └── gatekeeper_agent.py     # Release gatekeeper agent
│   │
│   ├── api/
│   │   ├── routes.py               # REST API endpoints
│   │   └── websocket.py            # WebSocket manager
│   │
│   ├── services/
│   │   └── database.py             # SQLite persistence service
│   │
│   └── modules/
│       ├── redteam/                # Red-team chaos modules (Member 2)
│       ├── sandbox/                # Local sandbox isolation (Member 2)
│       ├── forensics/              # Error classification & trace analysis (Member 3)
│       ├── repair/                 # Patch generator & git pipeline (Member 3)
│       ├── gatekeeper/             # Release gate & rollback policies (Member 3)
│       └── metrics/                # Telemetry logger & recovery metrics (Member 3)
│
├── frontend/
│   ├── public/                     # Static assets
│   ├── src/
│   │   ├── components/             # React dashboard components
│   │   ├── pages/                  # Page views
│   │   ├── three/                  # 3D Swarm neural mesh
│   │   ├── hooks/                  # Custom React hooks
│   │   ├── services/               # API & WebSocket client
│   │   └── App.jsx                 # Main application view
│   └── package.json                # Frontend package configuration
│
├── tests/
│   ├── security/                   # Security & sandbox isolation tests
│   ├── evaluation/                 # Evaluator & engine tests
│   ├── self_healing/               # Forensics, repair, & regression tests
│   └── integration/                # API contract & demo scenario tests
│
├── contracts/
│   └── api_contract.md             # Shared project API specifications
│
├── config/
│   └── settings.py                 # System configuration
│
├── docs/
│   └── architecture.md             # Technical architecture document
│
├── .gitignore
└── README.md
```

---

## 🔒 Team Development Rules
1. Never work directly on `main` — all features developed in dedicated member branches.
2. Respect folder boundaries — each member owns their assigned sub-packages.
3. No secrets, credentials, or binary virtual environments committed to source control.
4. Deterministic demo fallback allows seamless evaluation without external cloud dependencies.
