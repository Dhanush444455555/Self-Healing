# Aegis-Agent: Self-Healing Multi-Agent Workflow and Sandbox QA Swarm

Aegis-Agent is an autonomous resilience and security swarm designed for multi-agent workflows. It continuously audits, attacks, diagnoses, generates self-healing patches, verifies regression in sandboxes, and surfaces actionable telemetry to a real-time 3D dashboard.

## 4-Member Team Structure & Branches

1. `member-1/backend-orchestration`
   - Core workflow graph, state management, FastAPI routing, WebSockets, and Pydantic schemas.
2. `member-2/security-testing`
   - Red-team chaos engineering, adversarial prompt injections, guardrail bypasses, recon mapping.
3. `member-3/self-healing`
   - Trace forensics, root-cause diagnostics, automated patch synthesis, sandbox regression verification, human gatekeeper.
4. `member-4/3d-frontend`
   - Interactive 3D Three.js swarm mesh, real-time break-and-heal dashboard, diff review, approval gates, and live metrics.

## Key Metrics Demonstrated
- **MTTD (Mean Time to Detect)**: Real-time telemetry on threat recognition latency.
- **Patch Pass Rate**: Percentage of synthesized patches passing regression test suites.
- **Guardrail Catch Rate**: Percentage of adversarial attacks successfully caught before or after healing.

## Quickstart

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
python main.py
```
Backend runs at `http://localhost:8000`.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.
