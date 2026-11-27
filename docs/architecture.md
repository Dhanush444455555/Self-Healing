# Aegis-Agent Architecture

## System Overview

Aegis-Agent is a self-healing multi-agent QA swarm and resilience engine that autonomously discovers vulnerabilities, analyzes failures, generates self-healing patches, validates regression in isolated sandboxes, and gates deployment behind human-in-the-loop review.

```
+-----------------------------------------------------------------------------------+
|                              AEGIS-AGENT SWARM                                    |
|                                                                                   |
|  [Recon & Graph Mapping] --> [Red-Team Chaos Agent] --> [Forensics Analysis]     |
|                                                                |                  |
|                                                                v                  |
|  [Human Gatekeeper] <--- [Sandbox Verification] <--- [Patch Synthesis Agent]      |
|           |                                                                       |
|           +--> Approved: Hot-Reload / Registry Update                             |
|           +--> Rejected: Safe Rollback & Forensic Archive                         |
+-----------------------------------------------------------------------------------+
```

## Agent Swarm Roles

1. **Recon & Dependency Mapping Agent**:
   - Maps service endpoints, AST components, input validators, and dependencies.
   - Generates topology graph for vulnerability targeting.

2. **Red-Team Security Testing Agent**:
   - Executes multi-vector adversarial exploits (Prompt Injections, Jailbreaks, Denial-of-Wallet, Guardrail Bypasses).
   - Generates chaos telemetry, latency anomalies, and trace breaks.

3. **Trace Forensics & Root-Cause Agent**:
   - Captures stack traces, token logs, and execution graphs.
   - Pinpoints exact file, line number, vulnerability classification (CWE/OWASP), and failure signature.

4. **Self-Healing & Patch Synthesis Agent**:
   - Generates AST-aware patches and defensive wrappers.
   - Produces Git-compatible unified diffs.

5. **Regression Sandbox Agent**:
   - Executes synthesized patches in isolated sandboxes.
   - Runs adversarial tests against the patched code to ensure zero regression and verified attack neutralization.

6. **Release Gatekeeper Agent**:
   - Halts pipeline with human-in-the-loop prompt.
   - Accepts cryptographically signed or authenticated operator approval/rejection.

7. **3D Interactive Swarm Dashboard**:
   - Real-time Three.js visualization of the swarm topology.
   - Live break-and-heal telemetry, diff review, and live metrics (MTTD, Patch Pass Rate, Guardrail Catch Rate).
