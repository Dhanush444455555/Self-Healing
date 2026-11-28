import React from 'react';
import { SceneX } from '../three';

export default function LandingPage({ nodes, onLaunchCommand, onWatchDemo, onWhatAegisDoes, onStartJudge, onUpload }) {
  return (
    <div className="hero">
      <div className="bg">
        <SceneX nodes={nodes} hero />
        <div className="vig" />
      </div>
      <div className="fg">
        <div className="mono" style={{ color: 'var(--mut)', letterSpacing: '.3em' }}>
          IEEE WIE CODE 2026-27 PRESENTS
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
          {onUpload && (
            <button className="btn" onClick={onUpload} style={{ borderColor: 'var(--cy)', color: 'var(--cy)' }}>
              📁 Upload Project ZIP
            </button>
          )}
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
        PREVIEW - LOCAL DEMO, SIMULATED DATA, NOT LIVE
      </div>
    </div>
  );
}
