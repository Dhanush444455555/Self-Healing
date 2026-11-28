import { useEffect, useRef } from 'react'
import { ShieldAlert } from 'lucide-react'
import type { SwarmState } from '../types'

const KC = { probe: 'var(--amb)', blocked: 'var(--grn)', breach: 'var(--red)' } as const

export function RedTeamTerminal({ s }: { s: SwarmState }) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { const el = end.current?.parentElement; if (el) el.scrollTop = el.scrollHeight }, [s.attacks.length])
  const hot = s.surface >= 7
  return (
    <div className="glass" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <h3 style={{ fontSize: 14 }}>Red-team terminal</h3>
      <div>
        <div className="row" style={{ justifyContent: 'space-between' }}><small style={{ color: 'var(--mut)' }}>Attack surface score</small><b className="mono" style={{ color: hot ? 'var(--red)' : 'var(--cy)' }}>{s.attacks.length ? s.surface : '-'} / 10</b></div>
        <div className="meter" role="meter" aria-valuemin={1} aria-valuemax={10} aria-valuenow={s.surface}>
          {Array.from({ length: 10 }, (_, i) => <i key={i} style={i < (s.attacks.length ? s.surface : 0) ? { background: i >= 6 ? 'var(--red)' : i >= 3 ? 'var(--amb)' : 'var(--cy)' } : undefined} />)}
        </div>
      </div>
      <div className="term">
        {s.attacks.length ? s.attacks.map((a) => (
          <div key={a.id} className="ln"><span style={{ color: 'var(--mut)' }}>{a.t}</span> <span style={{ color: KC[a.kind] }}>[{a.kind.toUpperCase()}]</span> {a.name}{a.detail && <div style={{ color: 'var(--mut)', paddingLeft: 12 }}>{a.detail}</div>}</div>
        )) : <div className="ln" style={{ color: 'var(--mut)' }}>No chaos injected yet. Launch a swarm.</div>}
        <div ref={end} className="ln"><span className="cur" /></div>
      </div>
      {s.breach && (
        <div className="breach" role="alert">
          <div style={{ color: 'var(--red)', display: 'flex', gap: 6, alignItems: 'center', fontWeight: 700 }}><ShieldAlert size={16} />Breach detected</div>
          <div className="mono" style={{ marginTop: 6 }}><span style={{ color: 'var(--mut)' }}>Bypass type: </span>{s.breach.bypass}</div>
          <div className="mono" style={{ marginTop: 4, wordBreak: 'break-word' }}><span style={{ color: 'var(--mut)' }}>Payload: </span>{s.breach.payload}</div>
        </div>
      )}
    </div>
  )
}
