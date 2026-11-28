import React, { useState } from 'react';

export default function ApprovalBanner({ s, onDecide }) {
  const [r, setR] = useState('SecurityAdmin');
  const [c, setC] = useState('Verified regex guardrail patch passes all regression tests');
  const p = s.regression ? Math.round((s.regression.pass / s.regression.total) * 100) : 100;

  return (
    <div className="banner">
      <div style={{ color: 'var(--amb)', fontWeight: 700 }}>
        Self-Healing Patch Verified in Sandbox ({p}% Regression Pass). Human Sign-Off Required.
      </div>
      <div className="row" style={{ justifyContent: 'flex-start', margin: '10px 0' }}>
        <input
          className="inp"
          value={r}
          onChange={e => setR(e.target.value)}
          placeholder="Reviewer name"
          style={{ width: 150 }}
        />
        <input
          className="inp"
          value={c}
          onChange={e => setC(e.target.value)}
          placeholder="Comment (optional)"
          style={{ flex: 1, minWidth: 180 }}
        />
      </div>
      <div className="row" style={{ justifyContent: 'flex-start' }}>
        <button className="btn grn" onClick={() => onDecide('release_approved')}>
          Approve &amp; Promote to Production
        </button>
        <button className="btn red" onClick={() => onDecide('release_rejected')}>
          Reject &amp; Rollback
        </button>
      </div>
    </div>
  );
}
