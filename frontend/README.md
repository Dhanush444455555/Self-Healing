# AEGIS Command Center (React + TypeScript + Tailwind)

Mission-control dashboard for **Aegis-Agent**. Same look, 3D scenes, guide robot, Judge mode and Log Autopilot as the
`AEGIS // AI Reliability Command Center` HTML prototype, now wired to the FastAPI backend.

## Run
```bash
npm install
npm run dev        # http://localhost:5173
```
Backend expected at `http://localhost:8000` (WebSocket `ws://localhost:8000/ws/runs/{run_id}`).
Different host? Copy `.env.example` to `.env` and edit `VITE_API_URL` / `VITE_WS_URL`.

## How it behaves
- **Launch Swarm** (header) posts `POST /api/runs/demo` with the chosen scenario, then streams events over the WebSocket.
- If the backend is unreachable, the same UI runs a **built-in simulation** (header shows "Simulated") so the demo never dies on stage.
- All 16 backend event types are mapped onto the 10 nodes in `src/lib/swarm.ts` (`fromBackend`). After key events the app also reads
  `/traces`, `/failures`, `/patches` and `/runs/{id}` to fill latencies, forensics and the diff.
- Approve / Reject call `POST /api/runs/{id}/approve|reject` with reviewer and comment.

## Structure
```
src/
  types/        shared types
  services/     api.ts (every REST endpoint)
  hooks/        useWorkflowSocket (retrying WS), useSwarm (live + simulated state), useBackend (TanStack Query)
  lib/          swarm.ts (reducer + event mapping), simulator.ts (4 scenarios), legacy.ts (Autopilot rules)
  three/        SwarmScene.tsx, RobotGuide.tsx  (ported 1:1 from the HTML, three@0.128)
  components/   TopBar, PipelineView, RedTeamTerminal, HealingView (forensics + diff), GatekeeperBanner,
                OverviewView (Recharts), AutopilotView, GateView, MemoryView (RAG + runs table + DB), JudgeBar
  views/        Landing, Guide, Command
```

## Notes
- `three` is pinned to **0.128.0** so the scenes render exactly like the prototype. The two ported 3D files and `legacy.ts`
  carry `// @ts-nocheck`; everything else is typed. `npm run typecheck` runs `tsc`.
- Backend response bodies for `/failures`, `/patches`, `/traces`, `/metrics` and the RAG routes are read defensively
  (several field names accepted). If your field names differ, adjust `enrich()` in `useSwarm.ts` and `fromBackend()` in `swarm.ts`.
