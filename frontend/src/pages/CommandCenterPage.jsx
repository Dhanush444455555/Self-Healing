import React, { useState } from 'react';
import { NODES, COL, LABEL } from '../services/constants';
import { SceneX } from '../three';
import {
  Pipeline,
  DiffViewer,
  ReliabilityRings,
  BeforeAfterMetrics,
  Header,
  Sidebar,
  AgentInspectorCard,
  AgentPipelineBar,
  IssueReviewPanel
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
    hist,
    run,
    reset,
    decide,
    analyzeUploadedProject
  } = swarm;

  const [uploadedProject, setUploadedProject] = useState(null);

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
      <Header
        running={running}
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
                setUploadedProject({ projectId, runId });
                // Kick off swarm animation in background — do NOT switch tab
                if (analyzeUploadedProject) {
                  analyzeUploadedProject({ project_id: projectId });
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
              {uploadedProject && (
                <IssueReviewPanel
                  projectId={uploadedProject.projectId}
                  runId={uploadedProject.runId}
                />
              )}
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

          {tab === 'gate' && (
            <>
              <h2>Release gatekeeper</h2>
              {uploadedProject && (
                <IssueReviewPanel
                  projectId={uploadedProject.projectId}
                  runId={uploadedProject.runId}
                />
              )}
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
