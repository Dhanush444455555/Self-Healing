import { useState } from 'react'
import { Bug, GitCompare } from 'lucide-react'
import type { SwarmState } from '../types'

const KW = /\b(def|return|if|else|elif|raise|import|from|for|in|not|try|except|continue|while|class|None|True|False)\b/g
function hl(code: string) {
  const parts = code.split(/(#.*$|"[^"]*"|'[^']*')/g)
  return parts.map((p, i) => {
    if (!p) return null
    if (p.startsWith('#')) return <span key={i} className="tk-c">{p}</span>
    if (p[0] === '"' || p[0] === "'") return <span key={i} className="tk-s">{p}</span>
    return p.split(KW).map((q, j) => (j % 2 ? <span key={`${i}-${j}`} className="tk-k">{q}</span> : q))
  })
}

export function DiffViewer({ diff }: { diff: string }) {
  return (
    <div className="diff mono">
      {diff.split('\n').map((l, i) => {
        const add = l[0] === '+' && l[1] !== '+', del = l[0] === '-' && l[1] !== '-', hunk = l[0] === '@'
        return (
          <div key={i} className={add ? 'a' : del ? 'd' : hunk ? 'h' : ''}>
            <span style={{ color: 'var(--mut)', userSelect: 'none', display: 'inline-block', width: 28 }}>{i + 1}</span>
            <span className={del ? 'dl' : undefined}>{add || del ? <>{l[0]}{hl(l.slice(1))}</> : l || ' '}</span>
          </div>
        )
      })}
    </div>
  )
}

export function HealingView({ s }: { s: SwarmState }) {
  const [tab, setTab] = useState<'forensics' | 'diff'>('forensics')
  const f = s.failure
  return (
    <>
      <h2>Self-healing lab</h2>
      <div className="subtabs">
        <button className={tab === 'forensics' ? 'on' : ''} onClick={() => setTab('forensics')}><Bug size={15} />Forensics</button>
        <button className={tab === 'diff' ? 'on' : ''} onClick={() => setTab('diff')}><GitCompare size={15} />Self-Healing Diff</button>
      </div>
      {tab === 'forensics' && (
        <div className="glass">
          {f ? <>
            <div className="err" style={{ fontWeight: 700 }}>{f.type}</div>
            {f.cwe && <span className="badge" style={{ color: 'var(--amb)', borderColor: 'var(--amb)', margin: '8px 0' }}>{f.cwe}</span>}
            <div>{f.cause}</div>
            <div className="mono" style={{ color: 'var(--mut)', marginTop: 6 }}>Vulnerable file: {f.where}</div>
            {f.sev && <div style={{ marginTop: 8 }}>Severity: <b>{f.sev}</b>{f.fix && <> | Fix: {f.fix}</>}</div>}
            {f.evidence && <div className="mono" style={{ marginTop: 8, color: 'var(--mut)' }}>{f.evidence.map((e, i) => <div key={i}>{e}</div>)}</div>}
            {s.stack && <pre className="pre mono">{s.stack}</pre>}
          </> : <div className="empty">No failure detected yet. Launch a swarm from the header.</div>}
        </div>
      )}
      {tab === 'diff' && (
        <div className="glass">
          {s.confidence != null && <span className="badge" style={{ color: 'var(--grn)', borderColor: 'var(--grn)', marginRight: 8 }}>Confidence {Math.round(s.confidence <= 1 ? s.confidence * 100 : s.confidence)}%</span>}
          {s.rationale && <div style={{ color: 'var(--mut)', margin: '8px 0 12px' }}>{s.rationale}</div>}
          {s.diff ? <DiffViewer diff={s.diff} /> : <div className="empty">{s.nodes.patch.status === 'done' ? 'Patch created. Waiting for the diff from the backend.' : 'No patch yet.'}</div>}
        </div>
      )}
    </>
  )
}
