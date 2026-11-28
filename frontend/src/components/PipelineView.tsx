import { Box, ChevronRight, FlaskConical, Inbox, Microscope, Radar, ShieldCheck, Swords, Wrench } from 'lucide-react'
import { COL, LABEL } from '../lib/swarm'
import type { SwarmState } from '../types'

const STAGES = [
  ['intake', 'Intake', Inbox], ['recon', 'Recon', Radar], ['redteam', 'Red-Team', Swords], ['sandbox', 'Sandbox', Box],
  ['forensics', 'Forensics', Microscope], ['patch', 'Repair', Wrench], ['regression', 'Regression', FlaskConical], ['gatekeeper', 'Gatekeeper', ShieldCheck],
] as const

const STATE_WORD: Record<string, string> = { pending: 'idle', running: 'active', done: 'passed', failed: 'breached', wait: 'awaiting' }

export function PipelineView({ nodes, onSelect }: { nodes: SwarmState['nodes']; onSelect: (id: string) => void }) {
  return (
    <div className="pipe" role="list" aria-label="Swarm pipeline">
      {STAGES.map(([id, label, Icon], i) => {
        const n = nodes[id], c = COL[n.status]
        return (
          <div key={id} style={{ display: 'contents' }}>
            <button role="listitem" className={`stg ${n.status}`} onClick={() => onSelect(id)} title={LABEL[n.status]} style={{ textAlign: 'left', color: 'inherit', background: 'rgba(10,17,40,.6)' }}>
              <Icon size={18} color={c} />
              <b>{label}</b>
              <small style={{ color: c }}>{STATE_WORD[n.status]}</small>
              <span className="lat">{n.ms != null ? `${n.ms} ms` : n.status === 'running' ? '...' : '- ms'}</span>
            </button>
            {i < STAGES.length - 1 && <ChevronRight className="arr" size={16} />}
          </div>
        )
      })}
    </div>
  )
}
