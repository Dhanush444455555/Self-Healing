import React from 'react';

export default function Header({
  running,
  onStartJudge,
  onViewInfo,
  onViewHome
}) {
  return (
    <div className="top">
      <b style={{ letterSpacing: '.18em' }}>AEGIS</b>
      <span className="pill demo">LOCAL DEMO - SIMULATED, NOT LIVE</span>
      {running && <span className="pill live">Run active</span>}
      <span style={{ flex: 1 }} />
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
