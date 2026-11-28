import React from 'react';

export default function Header({
  running,
  onStartJudge,
  onViewInfo,
  onViewHome,
  onViewUpload
}) {
  return (
    <div className="top">
      <b style={{ letterSpacing: '.18em' }}>AEGIS</b>
      <span className="pill demo">LOCAL DEMO - SIMULATED, NOT LIVE</span>
      {running && <span className="pill live">Run active</span>}
      <span style={{ flex: 1 }} />
      {onViewUpload && (
        <button
          className="btn"
          onClick={onViewUpload}
          style={{ borderColor: 'var(--cy)', color: 'var(--cy)', display: 'inline-flex', alignItems: 'center', gap: 6 }}
        >
          📁 Upload Project ZIP
        </button>
      )}
      <button className="btn red" onClick={onStartJudge}>
        Judge mode
      </button>
      <button className="btn" onClick={onViewInfo}>
        What Aegis Does
      </button>
      <button className="btn" onClick={onViewHome}>
        Home
      </button>
    </div>
  );
}
