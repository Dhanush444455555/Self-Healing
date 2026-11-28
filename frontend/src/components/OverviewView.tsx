import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { pct, useMetrics } from '../hooks/useBackend'
import { NODES } from '../lib/swarm'
import type { HistItem } from '../hooks/useSwarm'
import type { SwarmState } from '../types'

export const Ring = ({ v, l, c }: { v: number; l: string; c: string }) => (
  <div className="glass" style={{ textAlign: 'center' }}>
    <svg width="110" height="110" viewBox="0 0 42 42" role="img" aria-label={`${l} ${Math.round(v)} percent`} style={{ display: 'inline-block' }}>
      <circle cx="21" cy="21" r="16" fill="none" stroke="#1b2a44" strokeWidth="4" />
      <circle cx="21" cy="21" r="16" fill="none" stroke={c} strokeWidth="4" strokeDasharray={`${v * 1.005} 100.5`} transform="rotate(-90 21 21)" strokeLinecap="round" />
      <text x="21" y="24" textAnchor="middle" fill="#d8e6f2" fontSize="8">{Math.round(v)}%</text>
    </svg>
    <div><small>{l}</small></div>
  </div>
)

const tip = { background: '#0a1128', border: '1px solid rgba(0,229,255,.22)', borderRadius: 8, color: '#d8e6f2' }

export function OverviewView({ hist, s, live }: { hist: HistItem[]; s: SwarmState; live: boolean }) {
  const { data: m, isLoading } = useMetrics()
  const n = hist.length
  const ms = hist.filter((h) => h.mttd != null), avg = ms.length ? ms.reduce((a, h) => a + (h.mttd as number), 0) / ms.length : null
  const pass = pct(m?.patch_pass_rate) ?? (n ? (hist.filter((h) => h.ok).length / n) * 100 : null)
  const catchR = pct(m?.guardrail_catch_rate) ?? (n ? (hist.filter((h) => h.caught).length / n) * 100 : null)
  const mttd = m?.mttd_ms != null ? m.mttd_ms / 1000 : avg
  const mttr = m?.mttr_ms != null ? m.mttr_ms / 1000 : null
  const stage = NODES.map((x) => ({ name: x.label.split(' ')[0], ms: s.nodes[x.id].ms ?? 0, status: s.nodes[x.id].status }))
  const runs = hist.map((h, i) => ({ run: `#${i + 1}`, mttd: h.mttd ?? 0, ok: h.ok }))
  const has = pass != null && catchR != null
  return (
    <>
      <h2>Reliability overview</h2>
      <div style={{ color: 'var(--amb)', fontSize: 13 }}>{m ? 'Live metrics from the backend (GET /api/metrics).' : 'Computed from the runs in this session. Start the backend for stored metrics.'}</div>
      {isLoading && !n ? <div className="cards">{[0, 1, 2].map((i) => <div key={i} className="glass"><div className="skel" style={{ height: 110 }} /></div>)}</div>
        : has ? <div className="cards">
          <div className="glass" style={{ textAlign: 'center' }}><small>Mean time to diagnosis</small><div style={{ fontSize: 26, margin: '12px 0' }}>{mttd != null ? mttd.toFixed(1) + ' s' : '-'}</div><small style={{ color: 'var(--mut)' }}>MTTR {mttr != null ? mttr.toFixed(1) + ' s' : '-'}</small></div>
          <Ring v={pass!} l="Patch pass rate" c="#22e5c8" /><Ring v={catchR!} l="Guardrail catch rate" c="#00e5ff" />
        </div> : <div className="empty">No completed runs yet. Launch a swarm, then approve or reject the patch.</div>}
      <div className="cards" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(320px,1fr))' }}>
        <div className="glass"><h3 style={{ fontSize: 14, marginBottom: 10 }}>Stage latency, current run (ms)</h3>
          <div style={{ height: 200 }}><ResponsiveContainer><BarChart data={stage}><CartesianGrid stroke="rgba(0,229,255,.08)" /><XAxis dataKey="name" stroke="#8aa0b8" fontSize={11} /><YAxis stroke="#8aa0b8" fontSize={11} /><Tooltip contentStyle={tip} cursor={{ fill: 'rgba(0,229,255,.06)' }} />
            <Bar dataKey="ms" radius={[3, 3, 0, 0]}>{stage.map((d, i) => <Cell key={i} fill={d.status === 'failed' ? '#ff2d3d' : d.status === 'done' ? '#22e5c8' : '#00e5ff'} />)}</Bar></BarChart></ResponsiveContainer></div>
          {!stage.some((d) => d.ms) && <small style={{ color: 'var(--mut)' }}>Latency appears as stages complete{live ? '' : ' (simulated timings)'}.</small>}</div>
        <div className="glass"><h3 style={{ fontSize: 14, marginBottom: 10 }}>Time to diagnosis per run (s)</h3>
          {n ? <div style={{ height: 200 }}><ResponsiveContainer><BarChart data={runs}><CartesianGrid stroke="rgba(0,229,255,.08)" /><XAxis dataKey="run" stroke="#8aa0b8" fontSize={11} /><YAxis stroke="#8aa0b8" fontSize={11} /><Tooltip contentStyle={tip} cursor={{ fill: 'rgba(0,229,255,.06)' }} />
            <Bar dataKey="mttd" radius={[3, 3, 0, 0]}>{runs.map((d, i) => <Cell key={i} fill={d.ok ? '#22e5c8' : '#ff2d3d'} />)}</Bar></BarChart></ResponsiveContainer></div>
            : <div className="empty">No runs yet.</div>}
          {n > 0 && <small style={{ color: 'var(--mut)' }}>Green: approved or clean. Red: rejected or blocked. {n} run(s).</small>}</div>
      </div>
    </>
  )
}
