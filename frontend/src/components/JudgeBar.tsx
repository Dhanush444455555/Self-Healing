import type { SwarmState } from '../types'

interface Props { s: SwarmState; mttd: number | null; simulated: boolean; onDecide: (k: 'approved' | 'rejected') => void; onAgain: () => void; onClose: () => void }

export function JudgeBar({ s, mttd, simulated, onDecide, onAgain, onClose }: Props) {
  const PH: [string, boolean][] = [['Break', s.nodes.sandbox.status === 'failed'], ['Diagnose', s.nodes.forensics.status === 'done'], ['Heal', s.nodes.patch.status === 'done'], ['Verify', s.nodes.regression.status === 'done'], ['Approve', !!s.decision]]
  return (
    <div className="glass" style={{ position: 'fixed', left: '50%', transform: 'translateX(-50%)', bottom: 16, zIndex: 20, width: 'min(720px,94vw)', borderColor: 'var(--amb)' }}>
      <div className="row" style={{ justifyContent: 'space-between' }}><b>Judge mode</b><span className="mono" style={{ color: 'var(--amb)' }}>{simulated ? 'simulated run' : 'live backend run'}</span></div>
      <div className="row" style={{ justifyContent: 'flex-start', margin: '8px 0' }}>{PH.map(([l, d]) => <span key={l} className="pill" style={{ color: d ? 'var(--grn)' : 'var(--mut)', borderColor: d ? 'var(--grn)' : 'var(--line)' }}>{l}</span>)}</div>
      <div style={{ minHeight: 24 }}>{s.decision ? `Done. Diagnosed in ${mttd != null ? mttd.toFixed(1) + ' s' : '-'}, ${s.regression ? s.regression.total - s.regression.pass : 0} regressions${simulated ? ' (simulated)' : ''}, decision: ${s.decision}.` : s.needs ? 'Your turn: review the diff in Self-Healing, then decide.' : s.logs.length ? s.logs[s.logs.length - 1].msg : 'Starting...'}</div>
      <div className="row" style={{ justifyContent: 'flex-start', marginTop: 8 }}>
        {s.needs && <><button className="btn" onClick={() => onDecide('approved')}>Approve</button><button className="btn red" onClick={() => onDecide('rejected')}>Reject</button></>}
        {s.done && <button className="btn" onClick={onAgain}>Run again</button>}
        <button className="btn" onClick={onClose}>Close</button>
      </div>
    </div>
  )
}
