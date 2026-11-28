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
  Sidebar
} from '../components';
import { ProjectUploadView } from '../components/ProjectUploadView';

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
    startJudge
  } = swarm;

  const running = Object.values(s.nodes).some(n => n.status === 'running');
  const failed = Object.values(s.nodes).some(n => n.status === 'failed');

  const node = NODES.find(n => n.id === sel);
  const ns = sel && s.nodes[sel];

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
                if (swarm.analyzeUploadedProject) {
                  swarm.analyzeUploadedProject({ project_id: projectId });
                } else {
                  setTab('monitor');
                }
              }}
              onSwitchToMonitor={() => setTab('monitor')}
            />
          )}

          {tab === 'monitor' && (
            <>
              <div className="row" style={{ justifyContent: 'flex-start' }}>
                <button className="btn red" onClick={run}>
                  Inject fault
                </button>
                <button className="btn" onClick={reset}>
                  Reset
                </button>
              </div>
              <div className="mon">
                <div className="stage" style={{ borderColor: failed ? 'var(--red)' : undefined }}>
                  <SceneX nodes={s.nodes} onSelect={setSel} />
                  <div className="vig" />
                </div>
                <div className="glass">
                  {node ? (
                    <>
                      <h3 style={{ fontSize: 16 }}>{node.label}</h3>
                      <p style={{ color: COL[ns.status], margin: '8px 0' }}>
                        {LABEL[ns.status]}
                      </p>
                      <div className="mono">Latest log: {ns.log || '-'}</div>
                    </>
                  ) : (
                    <div className="empty">Click a node to see its status and latest log. Drag to rotate.</div>
                  )}
                </div>
              </div>
              <div className="glass">
                <h3 style={{ fontSize: 14, marginBottom: 8 }}>Live agent log</h3>
                <div className="log mono">
                  {s.logs.length ? (
                    s.logs.map((l, i) => (
                      <div key={i}>
                        <span style={{ color: 'var(--mut)' }}>{l.t}</span>{' '}
                        <span style={{ color: /fail/.test(l.type) ? 'var(--red)' : 'var(--cy)' }}>
                          {l.type}
                        </span>{' '}
                        {l.msg}
                      </div>
                    ))
                  ) : (
                    <div className="empty">No events yet. Press Inject fault.</div>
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
