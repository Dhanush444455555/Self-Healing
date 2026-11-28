import { useState } from 'react'
import { useSwarm } from './hooks/useSwarm'
import { Landing } from './views/Landing'
import { Guide } from './views/Guide'
import { Command, type Tab } from './views/Command'
import { TopBar } from './components/TopBar'
import { JudgeBar } from './components/JudgeBar'
import type { Scenario } from './types'

export default function App() {
  const sw = useSwarm()
  const [view, setView] = useState<'landing' | 'info' | 'command'>('landing')
  const [tab, setTab] = useState<Tab>('monitor')
  const [scenario, setScenario] = useState<Scenario>('recoverable_failure')
  const [judge, setJudge] = useState(false)
  const running = Object.values(sw.s.nodes).some((n) => n.status === 'running')

  const launch = (sc: Scenario = scenario) => { setView('command'); setTab('monitor'); sw.launch(sc) }
  const startJudge = () => { setJudge(true); launch('recoverable_failure') }
  const autopilot = (t: string) => sw.autopilot(t)
  const openUpload = () => { setView('command'); setTab('upload') }
  const onAnalyzeProject = (runId: string, _projectId: string) => {
    sw.attachRun(runId)
    setView('command')
    setTab('monitor')
  }

  if (view === 'info') return <Guide onLaunch={() => setView('command')} onHome={() => setView('landing')} />
  if (view === 'landing') return (
    <Landing
      nodes={sw.s.nodes}
      onCommand={() => setView('command')}
      onDemo={() => launch('recoverable_failure')}
      onInfo={() => setView('info')}
      onJudge={startJudge}
      onUpload={openUpload}
    />
  )

  return (
    <div>
      {judge && <JudgeBar s={sw.s} mttd={sw.mttd} simulated={sw.mode !== 'live'} onDecide={(k) => sw.decide(k)} onAgain={startJudge} onClose={() => setJudge(false)} />}
      <TopBar scenario={scenario} setScenario={setScenario} onLaunch={() => launch()} running={running} mode={sw.mode} wsStatus={sw.wsStatus} hist={sw.hist}
        onJudge={startJudge} onInfo={() => setView('info')} onHome={() => setView('landing')} onUpload={openUpload} />
      <Command tab={tab} setTab={setTab} s={sw.s} mode={sw.mode} hist={sw.hist} error={sw.error} onDismissError={() => sw.setError(null)}
        onDecide={(k, r, c) => sw.decide(k, r, c)} onReset={sw.reset} onAutopilot={(t) => { const a = autopilot(t); return a }}
        onAnalyzeProject={onAnalyzeProject} />
    </div>
  )
}
