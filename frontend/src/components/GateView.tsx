import type { SwarmState } from '../types'

export function GateView({ s, onDecide }: { s: SwarmState; onDecide: (k: 'approved' | 'rejected') => void }) {
  const c = s.compare
  const rows = c ? [
    ['Pass rate', c.pass, (v: number) => v + '%', true], ['Latency', c.latency, (v: number) => v + ' s', false], ['Token cost', c.tokens, (v: number) => v.toLocaleString(), false],
  ] as const : []
  return (
    <>
      <h2>Release gatekeeper</h2>
      <div className="glass">Patch verified: <b>{s.nodes.regression.status === 'done' ? 'Yes' : 'No'}</b> | Decision: <b>{s.decision ?? (s.needs ? 'Waiting' : '-')}</b></div>
      {c ? (
        <div className="glass">
          <div style={{ color: 'var(--amb)', fontSize: 13 }}>{c.simulated ? 'Sample values for the simulated demo, not measured. ' : 'Measured by the backend gatekeeper. '}Red is before the patch, green is after.</div>
          {rows.map(([l, [b, a], fmt, good]) => { const m = Math.max(b, a) || 1; return (
            <div key={l} style={{ margin: '12px 0' }}>
              <div className="row" style={{ justifyContent: 'space-between' }}><b>{l}</b><span className="mono">{fmt(b)} to <span style={{ color: good ? 'var(--grn)' : 'var(--amb)' }}>{fmt(a)}</span></span></div>
              <div style={{ height: 7, background: '#ff2d3d', width: `${(b / m) * 100}%`, borderRadius: 3, margin: '4px 0' }} /><div style={{ height: 7, background: '#22e5c8', width: `${(a / m) * 100}%`, borderRadius: 3 }} />
            </div>) })}
        </div>
      ) : <div className="empty">Before and after numbers appear once a patch has been created.</div>}
      <div className="row" style={{ justifyContent: 'flex-start' }}>
        <button className="btn" disabled={!s.needs} onClick={() => onDecide('approved')}>Approve release</button>
        <button className="btn red" disabled={!s.needs} onClick={() => onDecide('rejected')}>Reject patch</button>
      </div>
    </>
  )
}
