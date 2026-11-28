import { RobotGuide } from '../three/RobotGuide'

export function Guide({ onLaunch, onHome }: { onLaunch: () => void; onHome: () => void }) {
  return (
    <div className="guide">
      <RobotGuide onLaunch={onLaunch} />
      <div className="row" style={{ position: 'absolute', top: 14, left: 14, zIndex: 3 }}><button className="btn" onClick={onHome}>Home</button></div>
    </div>
  )
}
