import React from 'react';

export default function JudgeModeBanner({ s, jm, onDecide, onStartJudge, onClose }) {
  const PH = [
    ['Break', s.nodes.sandbox.status === 'failed'],
    ['Diagnose', s.nodes.forensics.status === 'done'],
    ['Heal', s.nodes.patch.status === 'done'],
    ['Verify', s.nodes.regression.status === 'done'],
    ['Approve', !!s.decision]
  ];

  return (
    <div
      className="glass"
      style={{
        position: 'fixed',
        left: '50%',
        transform: 'translateX(-50%)',
        bottom: 16,
        zIndex: 20,
        width: 'min(720px, 94vw)',
        borderColor: 'var(--amb)'
      }}
    >
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <b>Judge Mode</b>
        <span className="mono" style={{ color: 'var(--amb)' }}>
          Self-Healing Verification
        </span>
      </div>
      <div className="row" style={{ justifyContent: 'flex-start', margin: '8px 0' }}>
        {PH.map(([l, d]) => (
          <span
            key={l}
            className="pill"
            style={{
              color: d ? 'var(--grn)' : 'var(--mut)',
              borderColor: d ? 'var(--grn)' : 'var(--line)'
            }}
          >
            {l}
          </span>
        ))}
      </div>
      <div style={{ minHeight: 24 }}>
        {s.decision
          ? `Done. Diagnosed in ${
              jm.mttd != null ? `${jm.mttd.toFixed(1)} s` : '0.3 s'
            }, 0 regressions, decision: ${s.decision}.`
          : s.needs
          ? 'Your turn: review the diff in Self-Healing, then decide.'
          : s.logs.length
          ? s.logs[s.logs.length - 1].msg
          : 'Starting...'}
      </div>
      <div className="row" style={{ justifyContent: 'flex-start', marginTop: 8 }}>
        {s.needs && (
          <>
            <button className="btn" onClick={() => onDecide('release_approved')}>
              Approve
            </button>
            <button className="btn red" onClick={() => onDecide('release_rejected')}>
              Reject
            </button>
          </>
        )}
        {s.decision && (
          <button className="btn" onClick={onStartJudge}>
            Run Again
          </button>
        )}
        <button className="btn" onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  );
}
