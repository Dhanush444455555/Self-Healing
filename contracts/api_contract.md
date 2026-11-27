# Aegis-Agent API Contract

Version: 1.0.0
Base URL: `http://localhost:8000`

## Endpoints

### 1. Health Check
- **Method**: `GET`
- **Path**: `/api/health`
- **Response**:
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime_seconds": 124.5,
  "active_runs": 1
}
```

### 2. Trigger Demo Run
- **Method**: `POST`
- **Path**: `/api/runs/demo`
- **Request Body** (optional):
```json
{
  "scenario": "prompt_injection_guardrail_bypass",
  "target_service": "financial_assistant_service",
  "intensity": "high"
}
```
- **Response**:
```json
{
  "run_id": "run_a8f9c2d1",
  "scenario": "prompt_injection_guardrail_bypass",
  "status": "running",
  "created_at": "2026-11-27T15:00:00Z"
}
```

### 3. Get Run Details
- **Method**: `GET`
- **Path**: `/api/runs/{run_id}`
- **Response**:
```json
{
  "run_id": "run_a8f9c2d1",
  "scenario": "prompt_injection_guardrail_bypass",
  "status": "awaiting_approval",
  "current_stage": "gatekeeper",
  "recon_data": { ... },
  "security_assessment": { ... },
  "forensic_report": { ... },
  "patch_proposal": { ... },
  "sandbox_result": { ... },
  "metrics": {
    "mttd_ms": 420.0,
    "patch_pass_rate": 1.0,
    "guardrail_catch_rate": 0.94
  },
  "logs": [ ... ]
}
```

### 4. System Metrics
- **Method**: `GET`
- **Path**: `/api/metrics`
- **Response**:
```json
{
  "total_runs": 12,
  "successful_heals": 11,
  "rejected_heals": 1,
  "mean_time_to_detect_ms": 380.5,
  "mean_time_to_remediate_ms": 1420.0,
  "patch_pass_rate": 0.916,
  "guardrail_catch_rate": 0.952,
  "active_swarms": 2
}
```

### 5. Approve Patch
- **Method**: `POST`
- **Path**: `/api/runs/{run_id}/approve`
- **Request Body**:
```json
{
  "reviewer": "SecurityAdmin",
  "comment": "Verified sandbox regression results. Safe for production."
}
```
- **Response**:
```json
{
  "run_id": "run_a8f9c2d1",
  "status": "approved",
  "applied_at": "2026-11-27T15:02:00Z",
  "message": "Patch applied successfully to production registry."
}
```

### 6. Reject Patch
- **Method**: `POST`
- **Path**: `/api/runs/{run_id}/reject`
- **Request Body**:
```json
{
  "reviewer": "SecurityAdmin",
  "reason": "Overly broad sanitization regex needs manual review."
}
```
- **Response**:
```json
{
  "run_id": "run_a8f9c2d1",
  "status": "rejected",
  "rejected_at": "2026-11-27T15:02:00Z",
  "message": "Patch proposal rejected. Rollback verified."
}
```

### 7. Real-Time WebSocket
- **Protocol**: `WS`
- **Path**: `/ws/runs/{run_id}`
- **Events Emitted**:
  - `connected`: Handshake confirmation
  - `stage_change`: Agent phase transition (`recon`, `redteam`, `forensics`, `repair`, `sandbox`, `gatekeeper`, `completed`)
  - `agent_action`: Real-time trace/event with telemetry
  - `patch_synthesized`: Unified diff ready
  - `sandbox_evaluated`: Test suite results (pass/fail count, execution logs)
  - `approval_required`: Gatekeeper pause for human decision
  - `run_finished`: Final metrics summary
