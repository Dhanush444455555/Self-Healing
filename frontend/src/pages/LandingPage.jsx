import React from 'react';
import { SceneX } from '../three';

export default function LandingPage({ nodes, onLaunchCommand, onWatchDemo, onWhatAegisDoes, onStartJudge }) {
  return (
    <div className="hero">
      <div className="bg">
        <SceneX nodes={nodes} hero />
        <div className="vig" />
      </div>
      <div className="fg">
        <div className="mono" style={{ color: 'var(--mut)', letterSpacing: '.3em' }}>
          AEGIS-AGENT // NVIDIA NIM &amp; LANGGRAPH
        </div>
        <h1>
          YOUR AI AGENTS.
          <br />
          SELF-HEALING. SELF-TESTING. TRUSTED.
        </h1>
        <p>
          An autonomous reliability engineering platform that tests, diagnoses, repairs and verifies AI
          workflows before deployment.
        </p>
        <div className="row">
          <button className="btn" onClick={onLaunchCommand}>
            Launch Command Center
          </button>
          <button className="btn red" onClick={onWatchDemo}>
            Watch Live Demo
          </button>
          <button className="btn" onClick={onWhatAegisDoes}>
            What Aegis Does
          </button>
          <button className="btn red" onClick={onStartJudge}>
            Judge Mode
          </button>
        </div>
      </div>
      <div className="ticker">
        MISSION CONTROL // ACTIVE DEFENSE &amp; SELF-HEALING QA SWARM
      </div>
    </div>
  );
}
