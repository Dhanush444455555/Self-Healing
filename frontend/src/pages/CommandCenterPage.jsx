import React from 'react';
import { NODES, COL, LABEL, SAMPLE } from '../services/constants';
import { SceneX } from '../three';
import {
  Pipeline,
  RedTeamTerminal,
  ApprovalBanner,
  DiffViewer,
  ReliabilityRings,
  BeforeAfterMetrics,
  JudgeModeBanner,
  Header,
  Sidebar
} from '../components';

export default function CommandCenterPage({
  tab,
  setTab,
  swarm,
  onViewHome,
  onViewInfo
}) {
  const {
    s,
    sel,
    setSel,
    sc,
    setSc,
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
        backendActive={s.backendActive}
        isRunning={running}
        scenario={sc}
        onScenarioChange={setSc}
        onLaunchSwarm={() => run()}
        onStartJudge={startJudge}
        onViewInfo={onViewInfo}
        onViewHome={onViewHome}
      />

      <div className="shell">
        <Sidebar activeTab={tab} onSelectTab={setTab} />

        <main className="main">
          {s.needs && <ApprovalBanner s={s} onDecide={decide} />}

          {tab === 'overview' && <ReliabilityRings hist={hist} />}

          {tab === 'monitor' && (
            <>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <h2>Swarm Pipeline</h2>
                <button className="btn" onClick={reset}>
                  Reset
                </button>
              </div>
              <Pipeline nodes={s.nodes} onSelect={setSel} />
              <RedTeamTerminal s={s} />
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
                    <div className="empty">
                      Click a node to see its status and latest log. Drag to rotate 3D cyber swarm.
                    </div>
                  )}
                </div>
              </div>
              <div className="glass">
                <h3 style={{ fontSize: 14, marginBottom: 8 }}>Live Agent Log Stream</h3>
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
                    <div className="empty">No events yet. Choose a scenario and press Launch Swarm.</div>
                  )}
                </div>
              </div>
            </>
          )}

          {tab === 'healing' && (
            <>
              <h2>Self-Healing Lab</h2>
              {s.confidence != null && (
                <div>
                  <span className="badge" style={{ color: 'var(--grn)', borderColor: 'var(--grn)' }}>
                    Confidence {Math.round(s.confidence * 100)}%
                  </span>{' '}
                  <span style={{ color: 'var(--mut)' }}>{s.rationale}</span>
                </div>
              )}
              <div className="glass">
                {s.failure ? (
                  <>
                    <div className="err" style={{ fontSize: 18, fontWeight: 700 }}>
                      {s.failure.type}
                    </div>
                    <div style={{ marginTop: 6 }}>{s.failure.cause}</div>
                    <div className="mono" style={{ color: 'var(--mut)', marginTop: 4 }}>
                      {s.failure.where}
                    </div>
                    {s.stack && <pre className="pre mono">{s.stack}</pre>}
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
                  <div className="empty">No failure detected yet. Launch a swarm from the header.</div>
                )}
              </div>
              <DiffViewer diff={s.diff} />
            </>
          )}

          {tab === 'auto' && (
            <>
              <h2>Log Autopilot</h2>
              <div className="glass">
                <p style={{ margin: '0 0 10px', color: 'var(--mut)' }}>
                  Paste an agent log. Aegis finds the failure, locates the evidence, builds a patch
                  using NVIDIA Nemotron and moves the workflow to approval, with zero manual intervention.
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
                    Run Autopilot
                  </button>
                  <button className="btn" onClick={() => setTxt(SAMPLE)}>
                    Load Sample Log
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
              <h2>Release Gatekeeper</h2>
              <div className="glass">
                Patch verified:{' '}
                <b>{s.nodes.regression.status === 'done' ? 'Yes' : 'No'}</b> | Decision:{' '}
                <b>{s.decision || (s.needs ? 'Waiting for Operator' : '-')}</b>
              </div>
              <BeforeAfterMetrics show={!!s.diff} />
              <div className="row" style={{ justifyContent: 'flex-start', marginTop: 14 }}>
                <button
                  className="btn"
                  disabled={!s.needs}
                  onClick={() => decide('release_approved')}
                >
                  Approve Release
                </button>
                <button
                  className="btn red"
                  disabled={!s.needs}
                  onClick={() => decide('release_rejected')}
                >
                  Reject Patch
                </button>
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
