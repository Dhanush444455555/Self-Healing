import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../services/api'
import { apply, fromBackend, initial, type Ev } from '../lib/swarm'
import { scenarioSteps } from '../lib/simulator'
import { analyze, mk } from '../lib/legacy'
import { useWorkflowSocket } from './useWorkflowSocket'
import type { Mode, Scenario, SwarmState, WsMessage } from '../types'

export interface HistItem { mttd: number | null; mttr: number | null; ok: boolean; caught: boolean; ms: number }

const arr = (v: any, ...k: string[]): any[] => (Array.isArray(v) ? v : k.map((x) => v?.[x]).find(Array.isArray) ?? [])
const nodeOf = (name: string) => {
  const n = name.toLowerCase()
  return n.includes('intake') ? 'intake' : n.includes('recon') ? 'recon' : n.includes('red') ? 'redteam' : n.includes('forensic') ? 'forensics'
    : n.includes('repair') || n.includes('patch') ? 'patch' : n.includes('regress') || n.includes('eval') ? 'regression'
    : n.includes('gate') ? 'gatekeeper' : n.includes('sandbox') ? 'sandbox' : null
}

/** Pulls extra detail from the REST telemetry endpoints (shapes are read defensively). */
async function enrich(runId: string, set: (f: (p: SwarmState) => SwarmState) => void) {
  const [det, fail, pat, tr] = await Promise.allSettled([api.run(runId), api.failures(runId), api.patches(runId), api.traces(runId)])
  set((p) => {
    const n: SwarmState = { ...p, nodes: { ...p.nodes } }
    if (fail.status === 'fulfilled') {
      const f = arr(fail.value, 'failures').slice(-1)[0]
      if (f && !p.failure) n.failure = { type: String(f.failure_type ?? f.type ?? 'Failure'), cause: String(f.root_cause ?? f.description ?? ''), where: String(f.file ?? f.location ?? ''), cwe: f.cwe ?? f.cwe_id, sev: f.severity }
    }
    if (pat.status === 'fulfilled') {
      const q = arr(pat.value, 'patches').slice(-1)[0]
      if (q) { n.diff = n.diff ?? q.unified_diff ?? q.diff ?? null; n.confidence = n.confidence ?? q.confidence ?? null; n.rationale = n.rationale ?? q.rationale ?? null }
    }
    if (tr.status === 'fulfilled') {
      arr(tr.value, 'traces').forEach((t) => {
        const id = nodeOf(String(t.agent ?? t.step ?? t.node ?? '')), ms = t.latency_ms ?? t.duration_ms
        if (id && ms != null && n.nodes[id]) n.nodes[id] = { ...n.nodes[id], ms: Number(ms) }
      })
    }
    if (det.status === 'fulfilled') {
      const rd = det.value?.release_decision ?? det.value?.gatekeeper ?? {}
      const b = rd.before, a = rd.after
      if (b && a && b.pass_rate != null && a.pass_rate != null)
        n.compare = { pass: [b.pass_rate, a.pass_rate], latency: [b.latency ?? 0, a.latency ?? 0], tokens: [b.token_cost ?? 0, a.token_cost ?? 0] }
    }
    return n
  })
}

export function useSwarm() {
  const [s, setS] = useState<SwarmState>(initial)
  const [mode, setMode] = useState<Mode>('idle')
  const [runId, setRunId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [hist, setHist] = useState<HistItem[]>([])
  const [mttd, setMttd] = useState<number | null>(null)
  const timers = useRef<number[]>([])
  const marks = useRef<{ tf?: number; t0?: number; mttd?: number; recorded?: boolean }>({})
  const runRef = useRef<string | null>(null)

  const clearTimers = () => { timers.current.forEach(clearTimeout); timers.current = [] }

  const dispatch = useCallback((evs: Ev[]) => {
    evs.forEach(([t, id, m, x]) => {
      const mk = marks.current, now = Date.now()
      if (t === 'test_failed' && !mk.tf) mk.tf = now
      if (t === 'failure_detected' && mk.tf) { mk.mttd = (now - mk.tf) / 1000; setMttd(mk.mttd) }
      setS((p) => apply(p, t, id, m, x))
    })
  }, [])

  const onWs = useCallback((m: WsMessage) => {
    dispatch(fromBackend(m))
    if (['PATCH_GENERATED', 'EVALUATION_COMPLETED', 'RUN_COMPLETED', 'RUN_FAILED', 'APPROVAL_REQUIRED'].includes(m.event_type) && runRef.current) enrich(runRef.current, setS)
  }, [dispatch])

  const ws = useWorkflowSocket(mode === 'live' ? runId : null, onWs)

  const reset = useCallback(() => {
    clearTimers(); setS(initial()); setRunId(null); runRef.current = null; setMode('idle'); setError(null); setMttd(null); marks.current = {}
  }, [])

  const play = useCallback((steps: ReturnType<typeof scenarioSteps>) => {
    let t = 0
    steps.forEach(([d, ...ev]) => { t += d; timers.current.push(window.setTimeout(() => dispatch([ev as Ev]), t)) })
  }, [dispatch])

  const launch = useCallback(async (scenario: Scenario) => {
    reset(); marks.current = { t0: Date.now() }
    try {
      const r = await api.startDemoRun(scenario)
      runRef.current = r.run_id; setRunId(r.run_id); setMode('live')
    } catch (e: any) {
      setMode('demo'); setError(`${e?.message ?? 'Backend offline'}. Running the built-in simulation instead.`)
      play(scenarioSteps(scenario))
    }
  }, [reset, play])

  const attachRun = useCallback((newRunId: string) => {
    reset()
    marks.current = { t0: Date.now() }
    runRef.current = newRunId
    setRunId(newRunId)
    setMode('live')
  }, [reset])

  /** Log Autopilot: local pattern rules drive the swarm, same as the HTML prototype. */
  const autopilot = useCallback((txt: string) => {
    const a = analyze(txt)
    clearTimers(); setS(initial()); setMode('demo'); marks.current = { t0: Date.now() }; setMttd(null)
    if (!a.hits.length) return a
    const r = a.hits[0].r, ev = a.hits[0].ev, ev4 = ev.slice(0, 4).map(([n, l]: [number, string]) => `line ${n}: ${l}`)
    play([
      [300, 'agent_started', 'intake', `Ingested ${a.n} log lines`], [600, 'agent_completed', 'intake'],
      [300, 'agent_started', 'recon', 'Mapping tools mentioned in the log'], [700, 'agent_completed', 'recon'],
      [300, 'agent_started', 'redteam', 'Replaying detected failure patterns'], [700, 'agent_completed', 'redteam'],
      [300, 'agent_started', 'sandbox', 'Re-checking failing step (simulated)'], [800, 'test_failed', 'sandbox', `${ev.length} matching log line(s)`],
      [400, 'agent_started', 'forensics', 'Reading evidence'],
      [800, 'failure_detected', 'forensics', `${r.type} - ${r.cwe}`, { failure: { type: r.type, cwe: r.cwe, cause: r.cause, where: r.file, sev: r.sev, fix: r.fix, evidence: ev4 } }],
      [400, 'agent_started', 'patch', 'Building patch from fix template'], [800, 'patch_created', 'patch', 'Patch created', { diff: mk(r), confidence: null, rationale: r.fix }],
      [400, 'agent_started', 'regression', 'Rule check on patch (simulated)'], [900, 'regression_completed', 'regression', 'Rule check passed. Real sandbox verification needs the backend.'],
      [400, 'approval_required', 'approval', 'Waiting for human approval'],
    ])
    return a
  }, [play])

  const decide = useCallback(async (kind: 'approved' | 'rejected', reviewer = 'Admin', comment = '') => {
    if (mode === 'live' && runId) {
      try {
        if (kind === 'approved') await api.approve(runId, { reviewer, comment: comment || 'Approved' })
        else await api.reject(runId, { reviewer, reason: comment || 'Requires review' })
        if (ws.status !== 'open') dispatch([[kind === 'approved' ? 'release_approved' : 'release_rejected', 'approval', `${reviewer}: ${comment || kind}`]])
      } catch (e: any) { setError(`Could not record the decision: ${e?.message}`) }
      return
    }
    dispatch([[kind === 'approved' ? 'release_approved' : 'release_rejected', 'approval', 'Decision recorded (simulated)']])
  }, [mode, runId, ws.status, dispatch])

  // Record each finished run once for the session stats.
  useEffect(() => {
    if (!s.done || marks.current.recorded) return
    marks.current.recorded = true
    const now = Date.now(), mk = marks.current
    setHist((h) => [...h, {
      mttd: mk.mttd ?? null, mttr: mk.tf ? (now - mk.tf) / 1000 : null,
      ok: s.decision === 'approved' || (s.decision === null && !s.failure), caught: !!s.failure || !!s.breach, ms: mk.t0 ? now - mk.t0 : 0,
    }])
  }, [s.done, s.decision, s.failure, s.breach])

  useEffect(() => () => clearTimers(), [])
  return { s, mode, runId, error, hist, mttd, wsStatus: ws.status, wsRetries: ws.retries, launch, reset, decide, autopilot, attachRun, setError }
}
