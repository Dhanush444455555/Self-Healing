import { SceneX } from '../three/SwarmScene'
import type { SwarmState } from '../types'

interface Props {
  nodes: SwarmState['nodes'];
  onCommand: () => void;
  onDemo: () => void;
  onInfo: () => void;
  onJudge: () => void;
  onUpload?: () => void;
}

export function Landing({ nodes, onCommand, onDemo, onInfo, onJudge, onUpload }: Props) {
  return (
    <div className="hero">
      <div className="bg"><SceneX nodes={nodes} hero /><div className="vig" /></div>
      <div className="fg">
        <div className="mono" style={{ color: 'var(--mut)', letterSpacing: '.3em' }}>IEEE WIE CODE 2026-27 PRESENTS</div>
        <h1>YOUR AI AGENTS.<br />SELF-HEALING. SELF-TESTING. TRUSTED.</h1>
        <p>An autonomous reliability engineering platform that tests, diagnoses, repairs and verifies AI workflows before deployment.</p>
        <div className="row">
          <button className="btn" onClick={onCommand}>Launch Command Center</button>
          {onUpload && <button className="btn" onClick={onUpload} style={{ borderColor: 'var(--cy)', color: 'var(--cy)' }}>Upload Project ZIP</button>}
          <button className="btn red" onClick={onDemo}>Watch Live Demo</button>
          <button className="btn" onClick={onInfo}>What Aegis Does</button>
          <button className="btn red" onClick={onJudge}>Judge Mode</button>
        </div>
      </div>
      <div className="ticker">LIVE BACKEND WHEN AVAILABLE - OTHERWISE LOCAL SIMULATION</div>
    </div>
  )
}
