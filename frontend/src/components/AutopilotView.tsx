import { useState } from 'react'
import { SAMPLE } from '../lib/legacy'
import { api } from '../services/api'

interface Props { onRun: (txt: string) => any; onSwitch: () => void }

export function AutopilotView({ onRun, onSwitch }: Props) {
  const [txt, setTxt] = useState(''), [fnd, setFnd] = useState<any>(null), [msg, setMsg] = useState<string | null>(null)
  const run = () => { setMsg(null); const a = onRun(txt); setFnd(a); if (a?.hits?.length) onSwitch() }
  const sendToBackend = async () => {
    try { const r = await api.startCustomRun({ workflow_name: 'pasted_agent_log', prompt_templates: [txt], tools_declared: [], scenario: 'recoverable_failure' }); setMsg(`Sent to backend as run ${r.run_id}.`) }
    catch (e: any) { setMsg(`Could not reach the backend: ${e?.message}`) }
  }
  return (
    <>
      <h2>Log autopilot</h2>
      <div className="glass">
        <p style={{ margin: '0 0 10px', color: 'var(--mut)' }}>Paste an agent log. Aegis finds the failure, locates the evidence, builds a patch and moves the workflow to approval, with no clicks in between.</p>
        <textarea value={txt} onChange={(e) => setTxt(e.target.value)} placeholder="Paste your agent log here" aria-label="Agent log" className="mono" style={{ width: '100%', height: 200, background: '#05060a', color: '#d8e6f2', border: '1px solid var(--line)', borderRadius: 8, padding: 10 }} />
        <div className="row" style={{ justifyContent: 'flex-start', marginTop: 10 }}>
          <button className="btn" disabled={!txt.trim()} onClick={run}>Run autopilot</button>
          <button className="btn" onClick={() => setTxt(SAMPLE)}>Load sample log</button>
          <button className="btn" disabled={!txt.trim()} onClick={sendToBackend}>Send to backend</button>
        </div>
        {msg && <div className="mono" style={{ marginTop: 8, color: 'var(--mut)' }}>{msg}</div>}
      </div>
      {fnd && (fnd.hits.length
        ? <div className="glass"><h3 style={{ fontSize: 14, marginBottom: 8 }}>Detected in {fnd.n} lines</h3>
          {fnd.hits.map((h: any, i: number) => <div key={h.r.id} className="mono" style={{ margin: '4px 0' }}><b style={{ color: i ? 'var(--amb)' : 'var(--red)' }}>{h.r.sev}</b> {h.r.type}: {h.ev.length} line(s){i === 0 ? ' (fixing this first)' : ''}</div>)}
          <div style={{ color: 'var(--mut)', marginTop: 8 }}>Analysis uses local pattern rules and fix templates. Patches are not verified until the real sandbox backend runs them.</div></div>
        : <div className="empty">No known failure pattern found in this log. Try a log with errors such as 429, 500, timeout, malformed JSON, missing keys or prompt injection.</div>)}
    </>
  )
}
