import React from 'react';
import { SCN } from '../services/constants';

export default function Header({
  backendActive,
  isRunning,
  scenario,
  onScenarioChange,
  onLaunchSwarm,
  onStartJudge,
  onViewInfo,
  onViewHome
}) {
  return (
    <div className="top">
      <b style={{ letterSpacing: '.18em' }}>AEGIS COMMAND CENTER</b>
      {backendActive ? (
        <span className="pill live">BACKEND LIVE (NVIDIA NIM)</span>
      ) : (
        <span className="pill demo">STANDALONE / LIVE HYBRID</span>
      )}
      {isRunning && <span className="pill live">RUN ACTIVE</span>}
      <span style={{ flex: 1 }} />
      <select
        className="sel"
        value={scenario}
        onChange={e => onScenarioChange(e.target.value)}
        aria-label="Scenario"
      >
        {SCN.map(([k, l]) => (
          <option key={k} value={k}>
            {l}
          </option>
        ))}
      </select>
      <button className="btn red" disabled={isRunning} onClick={onLaunchSwarm}>
        Launch Swarm
      </button>
      <button className="btn" onClick={onStartJudge}>
        Judge Mode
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
