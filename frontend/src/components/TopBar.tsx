import { Activity, Cpu, Play, Wifi, WifiOff, UploadCloud } from 'lucide-react'
import { SCENARIOS } from '../lib/simulator'
import { pct, useHealth, useMetrics } from '../hooks/useBackend'
import type { Mode, Scenario, WsStatus } from '../types'
import type { HistItem } from '../hooks/useSwarm'

interface Props {
  scenario: Scenario; setScenario: (s: Scenario) => void; onLaunch: () => void; running: boolean
  mode: Mode; wsStatus: WsStatus; hist: HistItem[]; onJudge: () => void; onInfo: () => void; onHome: () => void
  onUpload?: () => void
}

export function TopBar({ scenario, setScenario, onLaunch, running, mode, wsStatus, hist, onJudge, onInfo, onHome, onUpload }: Props) {
  const health = useHealth(), metrics = useMetrics()
  const online = !!health.data, m = metrics.data
  const avg = (k: 'mttd' | 'mttr') => { const v = hist.map((h) => h[k]).filter((x): x is number => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null }
  const mttd = m?.mttd_ms != null ? m.mttd_ms / 1000 : avg('mttd'), mttr = m?.mttr_ms != null ? m.mttr_ms / 1000 : avg('mttr')
  const pass = pct(m?.patch_pass_rate) ?? (hist.length ? (hist.filter((h) => h.ok).length / hist.length) * 100 : null)
  const catchR = pct(m?.guardrail_catch_rate) ?? (hist.length ? (hist.filter((h) => h.caught).length / hist.length) * 100 : null)
  const resilience = pass != null && catchR != null ? Math.round((pass + catchR) / 2) : null
  const f = (v: number | null, u: string, d = 1) => (v == null ? '-' : v.toFixed(d) + u)
  const model = health.data?.llm_model ?? health.data?.model ?? 'NVIDIA Nemotron 3.5 Lightning'

  const conn = mode === 'demo' ? { c: 'var(--amb)', t: 'Simulated', Icon: WifiOff }
    : wsStatus === 'open' ? { c: 'var(--grn)', t: 'WebSocket connected', Icon: Wifi }
    : wsStatus === 'connecting' ? { c: 'var(--cy)', t: 'Connecting...', Icon: Wifi }
    : { c: online ? 'var(--cy)' : 'var(--red)', t: mode === 'live' ? 'WebSocket disconnected' : online ? 'Backend online' : 'Backend offline', Icon: online ? Wifi : WifiOff }

  return (
    <div className="top">
      <b style={{ letterSpacing: '.18em' }}>AEGIS</b>
      <span className="pill" style={{ color: conn.c, borderColor: conn.c, display: 'inline-flex', gap: 6, alignItems: 'center' }}><conn.Icon size={13} />{conn.t}</span>
      <span className="pill" title={health.isLoading ? 'Checking backend' : online ? 'LLM reachable' : 'Backend offline'} style={{ color: online ? 'var(--grn)' : 'var(--amb)', borderColor: online ? 'var(--grn)' : 'var(--amb)', display: 'inline-flex', gap: 6, alignItems: 'center' }}>
        <span className="dot" style={{ width: 7, height: 7 }} /><Cpu size={13} />{model}
      </span>
      {running && <span className="pill live" style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}><Activity size={13} />Run active</span>}
      <div style={{ display: 'flex', gap: 18, marginLeft: 8, flexWrap: 'wrap' }}>
        <div className="mini"><small>MTTD</small><b>{f(mttd, ' s')}</b></div>
        <div className="mini"><small>MTTR</small><b>{f(mttr, ' s')}</b></div>
        <div className="mini"><small>Resilience</small><b>{resilience == null ? '-' : resilience + '%'}</b></div>
        <div className="mini"><small>Active swarms</small><b>{health.data?.active_runs ?? (running ? 1 : 0)}</b></div>
      </div>
      <span style={{ flex: 1 }} />
      <select className="sel" value={scenario} onChange={(e) => setScenario(e.target.value as Scenario)} aria-label="Trigger scenario">
        {SCENARIOS.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
      </select>
      {onUpload && (
        <button className="btn" onClick={onUpload} style={{ display: 'inline-flex', gap: 6, alignItems: 'center', borderColor: 'var(--cy)', color: 'var(--cy)' }}>
          <UploadCloud size={14} />Upload ZIP
        </button>
      )}
      <button className="btn red" onClick={onLaunch} disabled={running} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}><Play size={14} />Launch Swarm</button>
      <button className="btn" onClick={onJudge}>Judge mode</button>
      <button className="btn" onClick={onInfo}>What Aegis Does</button>
      <button className="btn" onClick={onHome}>Home</button>
    </div>
  )
}
