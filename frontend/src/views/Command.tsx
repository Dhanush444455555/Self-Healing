import { useState } from 'react'
import { SceneX } from '../three/SwarmScene'
import { COL, LABEL, NODES } from '../lib/swarm'
import { PipelineView } from '../components/PipelineView'
import { RedTeamTerminal } from '../components/RedTeamTerminal'
import { HealingView } from '../components/HealingView'
import { GatekeeperBanner } from '../components/GatekeeperBanner'
import { OverviewView } from '../components/OverviewView'
import { AutopilotView } from '../components/AutopilotView'
import { ProjectUploadView } from '../components/ProjectUploadView'
import { GateView } from '../components/GateView'
import { MemoryView } from '../components/MemoryView'
import type { Mode, SwarmState } from '../types'
import type { HistItem } from '../hooks/useSwarm'

export type Tab = 'overview' | 'upload' | 'auto' | 'monitor' | 'healing' | 'gate' | 'memory'
const TABS: [Tab, string][] = [
  ['overview', 'Overview'],
  ['upload', 'ZIP Upload'],
  ['auto', 'Log Autopilot'],
  ['monitor', 'Workflow Monitor'],
  ['healing', 'Self-Healing'],
  ['gate', 'Release Gatekeeper'],
  ['memory', 'Failure Memory']
]

interface Props {
  tab: Tab; setTab: (t: Tab) => void; s: SwarmState; mode: Mode; hist: HistItem[]; error: string | null; onDismissError: () => void
  onDecide: (k: 'approved' | 'rejected', reviewer?: string, comment?: string) => void; onReset: () => void; onAutopilot: (t: string) => any
  onAnalyzeProject?: (runId: string, projectId: string) => void
}

export function Command({ tab, setTab, s, mode, hist, error, onDismissError, onDecide, onReset, onAutopilot, onAnalyzeProject }: Props) {
  const [sel, setSel] = useState<string | null>(null)
  const failed = Object.values(s.nodes).some((n) => n.status === 'failed')
  const node = NODES.find((n) => n.id === sel), ns = sel ? s.nodes[sel] : null
  return (
    <div className="shell">
      <nav className="side">{TABS.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</nav>
      <main className="main">
        {error && <div className="glass" style={{ borderColor: 'var(--amb)', color: 'var(--amb)', display: 'flex', justifyContent: 'space-between', gap: 12 }}><span>{error}</span><button className="btn sm" onClick={onDismissError}>Dismiss</button></div>}
        {s.needs && <GatekeeperBanner s={s} onDecide={onDecide} />}

        {tab === 'overview' && <OverviewView hist={hist} s={s} live={mode === 'live'} />}
        {tab === 'upload' && (
          <ProjectUploadView
            onAnalyzeStarted={(runId, projectId) => {
              onAnalyzeProject?.(runId, projectId)
              setTab('monitor')
            }}
            onSwitchToMonitor={() => setTab('monitor')}
          />
        )}
        {tab === 'auto' && <AutopilotView onRun={onAutopilot} onSwitch={() => setTab('monitor')} />}
        {tab === 'monitor' && <>
          <div className="row" style={{ justifyContent: 'space-between' }}><h2>Swarm pipeline</h2><button className="btn" onClick={onReset}>Reset</button></div>
          <PipelineView nodes={s.nodes} onSelect={setSel} />
          <div className="cols">
            <RedTeamTerminal s={s} />
            <div className="stage" style={{ borderColor: failed ? 'var(--red)' : undefined }}><SceneX nodes={s.nodes} onSelect={setSel} /><div className="vig" /></div>
            <div className="glass">{node && ns ? <><h3 style={{ fontSize: 16 }}>{node.label}</h3><p style={{ color: COL[ns.status], margin: '8px 0' }}>{LABEL[ns.status]}{ns.ms != null ? ` - ${ns.ms} ms` : ''}</p><div className="mono">Latest log: {ns.log || '-'}</div></>
              : <div className="empty">Click a node to see its status and latest log. Drag the 3D view to rotate.</div>}</div>
          </div>
          <div className="glass"><h3 style={{ fontSize: 14, marginBottom: 8 }}>Live agent log</h3>
            <div className="log mono">{s.logs.length ? s.logs.map((l, i) => <div key={i}><span style={{ color: 'var(--mut)' }}>{l.t}</span> <span style={{ color: /fail/.test(l.type) ? 'var(--red)' : 'var(--cy)' }}>{l.type}</span> {l.msg}</div>) : <div className="empty">No events yet. Choose a scenario and press Launch Swarm.</div>}</div></div>
        </>}
        {tab === 'healing' && <HealingView s={s} />}
        {tab === 'gate' && <GateView s={s} onDecide={(k) => onDecide(k)} />}
        {tab === 'memory' && <MemoryView />}
      </main>
    </div>
  )
}
