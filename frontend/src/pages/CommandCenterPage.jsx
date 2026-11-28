import React from 'react';
import { NODES, COL, LABEL, SAMPLE } from '../services/constants';
import { SceneX } from '../three';
import {
  Pipeline,
  DiffViewer,
  ReliabilityRings,
  BeforeAfterMetrics,
  JudgeModeBanner,
  Header,
  Sidebar,
  AgentInspectorCard,
  AgentPipelineBar
} from '../components';
import { ProjectUploadView } from '../components/ProjectUploadView';
import { AGENT_REGISTRY } from '../services/agentMeta';
import PromptLibraryView from '../views/PromptLibraryView';
import HallucinationTestingView from '../views/HallucinationTestingView';

export default function CommandCenterPage({
  tab,
  setTab,
  swarm,
  onViewHome,
  onViewInfo,
  onViewUpload
}) {
  const {
    s,
    sel,
    setSel,
    txt,
    setTxt,
    fnd,
    hist,
    judge,
    setJudge,
    jm,
    run,
    reset,
    auto,
    decide,
    startJudge,
    analyzeUploadedProject
  } = swarm;

  const running = Object.values(s.nodes).some(n => n.status === 'running');
  const failed = Object.values(s.nodes).some(n => n.status === 'failed');

  // Determine currently active agent node
  const activeRunningNode = Object.keys(s.nodes).find(k => s.nodes[k].status === 'running');
  const activeFailedNode = Object.keys(s.nodes).find(k => s.nodes[k].status === 'failed');
  const activeWaitNode = Object.keys(s.nodes).find(k => s.nodes[k].status === 'wait');

  // Auto-focus active agent if none manually clicked
  const effectiveSel = sel || activeRunningNode || activeFailedNode || activeWaitNode || 'recon';

  const [activePromptForTest, setActivePromptForTest] = React.useState(null);

  return (
    <div>
      {judge && (
        <JudgeModeBanner
          s={s}
          jm={jm}
          onDecide={decide}
          onStartJudge={startJudge}
          onClose={() => setJudge(false)}
        />
      )}

      <Header
        running={running}
        onStartJudge={startJudge}
        onViewInfo={onViewInfo}
        onViewHome={onViewHome}
        onViewUpload={onViewUpload}
      />

      <div className="shell">
        <Sidebar activeTab={tab} onSelectTab={setTab} />

        <main className="main">
          {tab === 'overview' && <ReliabilityRings hist={hist} />}

          {tab === 'upload' && (
            <ProjectUploadView
              onAnalyzeStarted={(runId, projectId) => {
                if (analyzeUploadedProject) {
                  analyzeUploadedProject({ project_id: projectId });
                } else {
                  setTab('monitor');
                }
              }}
              onSwitchToMonitor={() => setTab('monitor')}
            />
          )}

          {tab === 'prompts' && (
            <PromptLibraryView
              onRunTest={(prompt) => {
                setActivePromptForTest(prompt);
                setTab('hallucination');
              }}
            />
          )}

          {tab === 'hallucination' && (
            <HallucinationTestingView
              initialPrompt={activePromptForTest}
            />
          )}

          {tab === 'monitor' && (
            <>
              {/* Clean Actions Toolbar */}
              <div className="row" style={{ justifyContent: 'flex-start', alignItems: 'center', gap: 10 }}>
                <button className="btn red" onClick={run}>
                  Inject fault & heal
                </button>
                <button
                  className="btn"
                  onClick={() => {
                    if (analyzeUploadedProject) {
                      analyzeUploadedProject({
                        detected_entrypoints: ['agent_graph.py'],
                        extracted_files_count: 21
                      });
                    } else {
                      run();
                    }
                  }}
                >
                  Analyze codebase
                </button>
                <button className="btn" onClick={reset}>
                  Reset
                </button>

                {running && (
                  <div
                    style={{
                      marginLeft: 'auto',
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      fontSize: 12,
                      color: 'var(--cy)',
                      fontWeight: 600
                    }}
                  >
                    <span
                      style={{
                        width: 7,
                        height: 7,
                        borderRadius: '50%',
                        background: 'var(--cy)'
                      }}
                    />
                    <span>Active: {AGENT_REGISTRY[activeRunningNode]?.name || 'Agent Swarm'}</span>
                  </div>
                )}
              </div>

              {/* Clean Agent Lifecycle Bar without scrollbars */}
              <AgentPipelineBar
                nodesState={s.nodes}
                selectedNodeId={effectiveSel}
                onSelectNode={setSel}
              />

              {/* 3D Scene + Pixel-Perfect Aligned Agent Inspector Card */}
              <div className="mon" style={{ gridTemplateColumns: '1fr 320px', alignItems: 'stretch' }}>
                <div className="stage" style={{ borderColor: failed ? 'var(--red)' : undefined, height: 460 }}>
                  <SceneX nodes={s.nodes} onSelect={setSel} />
                  <div className="vig" />
                </div>

                <div style={{ height: 460 }}>
                  <AgentInspectorCard
                    selectedNodeId={effectiveSel}
                    nodesState={s.nodes}
                    activeNodeId={activeRunningNode || activeFailedNode}
                  />
                </div>
              </div>

              {/* Clean Live Agent Log */}
              <div className="glass">
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                  <h3 style={{ fontSize: 13, margin: 0, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                    Live Agent Log
                  </h3>
                  <span style={{ fontSize: 11, color: 'var(--mut)' }}>
                    {s.logs.length ? `${s.logs.length} events` : 'Idle'}
                  </span>
                </div>

                <div className="log mono" style={{ maxHeight: 180, overflowY: 'auto' }}>
                  {s.logs.length ? (
                    s.logs.map((l, i) => {
                      const isFail = /fail/.test(l.type);
                      const color = isFail ? 'var(--red)' : 'var(--cy)';

                      return (
                        <div key={i} style={{ padding: '2px 0', fontSize: 12 }}>
                          <span style={{ color: 'var(--mut)' }}>{l.t}</span>{' '}
                          <span style={{ color, fontWeight: 600 }}>{l.type}</span>{' '}
                          <span style={{ color: '#d8e6f2' }}>{l.msg}</span>
                        </div>
                      );
                    })
                  ) : (
                    <div className="empty" style={{ padding: 14 }}>
                      No events yet. Click <b>"Inject fault & heal"</b> or <b>"Analyze codebase"</b>.
                    </div>
                  )}
                </div>
              </div>
            </>
          )}

          {tab === 'healing' && (
            <>
              <h2>Self-healing lab</h2>
              <div className="glass">
                {s.failure ? (
                  <>
                    <div className="err">{s.failure.type}</div>
                    <div>{s.failure.cause}</div>
                    <div className="mono" style={{ color: 'var(--mut)' }}>
                      {s.failure.where}
                    </div>
                    {s.failure.sev && (
                      <div style={{ marginTop: 8 }}>
                        Severity: <b>{s.failure.sev}</b> | Fix: {s.failure.fix}
                      </div>
                    )}
                    {s.failure.evidence && (
                      <div className="mono" style={{ marginTop: 8, color: 'var(--mut)' }}>
                        {s.failure.evidence.map((e, i) => (
                          <div key={i}>{e}</div>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <div className="empty">No failure detected yet. Inject a fault from the Workflow Monitor.</div>
                )}
              </div>
              <DiffViewer diff={s.diff} />
            </>
          )}

          {tab === 'auto' && (
            <>
              <h2>Log autopilot</h2>
              <div className="glass">
                <p style={{ margin: '0 0 10px', color: 'var(--mut)' }}>
                  Paste an agent log. Aegis finds the failure, locates the evidence, builds a patch and moves the
                  workflow to approval, with no clicks in between.
                </p>
                <textarea
                  value={txt}
                  onChange={e => setTxt(e.target.value)}
                  placeholder="Paste your agent log here"
                  aria-label="Agent log"
                  className="mono"
                  style={{
                    width: '100%',
                    height: 200,
                    background: '#05060a',
                    color: '#d8e6f2',
                    border: '1px solid var(--line)',
                    borderRadius: 8,
                    padding: 10
                  }}
                />
                <div className="row" style={{ justifyContent: 'flex-start', marginTop: 10 }}>
                  <button className="btn" disabled={!txt.trim()} onClick={auto}>
                    Run autopilot
                  </button>
                  <button className="btn" onClick={() => setTxt(SAMPLE)}>
                    Load sample log
                  </button>
                </div>
              </div>
              {fnd &&
                (fnd.hits.length ? (
                  <div className="glass">
                    <h3 style={{ fontSize: 14, marginBottom: 8 }}>Detected in {fnd.n} lines</h3>
                    {fnd.hits.map((h, i) => (
                      <div key={h.r.id} className="mono" style={{ margin: '4px 0' }}>
                        <b style={{ color: i ? 'var(--amb)' : 'var(--red)' }}>{h.r.sev}</b> {h.r.type}:{' '}
                        {h.ev.length} line(s){i === 0 ? ' (fixing this first)' : ''}
                      </div>
                    ))}
                    <div style={{ color: 'var(--mut)', marginTop: 8 }}>
                      Analysis uses local pattern rules and fix templates. Patches are not verified until the real
                      sandbox backend runs them.
                    </div>
                  </div>
                ) : (
                  <div className="empty">
                    No known failure pattern found in this log. Try a log with errors such as 429, 500,
                    timeout, malformed JSON, missing keys or prompt injection.
                  </div>
                ))}
            </>
          )}

          {tab === 'gate' && (
            <>
              <h2>Release gatekeeper</h2>
              <div className="glass">
                Patch verified: <b>{s.nodes.regression.status === 'done' ? 'Yes' : 'No'}</b> | Decision:{' '}
                <b>{s.decision || (s.needs ? 'Waiting' : '-')}</b>
              </div>
              <BeforeAfterMetrics show={!!s.diff} />
              <div className="row" style={{ justifyContent: 'flex-start', marginTop: 14 }}>
                <button
                  className="btn"
                  disabled={!s.needs}
                  onClick={() => decide('release_approved')}
                >
                  Approve release
                </button>
                <button
                  className="btn red"
                  disabled={!s.needs}
                  onClick={() => decide('release_rejected')}
                >
                  Reject patch
                </button>
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
