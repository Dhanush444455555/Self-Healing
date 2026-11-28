import React from 'react';
import { AGENT_REGISTRY } from '../services/agentMeta';
import { COL, LABEL } from '../services/constants';

export default function AgentInspectorCard({ selectedNodeId, nodesState, activeNodeId }) {
  const currentId = selectedNodeId || activeNodeId || 'recon';
  const meta = AGENT_REGISTRY[currentId] || AGENT_REGISTRY.recon;
  const state = (nodesState && nodesState[currentId]) || { status: 'pending', log: '' };
  const isRunning = state.status === 'running';
  const isDone = state.status === 'done';
  const isFailed = state.status === 'failed';
  const statusColor = COL[state.status] || '#3b4a63';

  return (
    <div
      className="glass"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
        height: '100%',
        boxSizing: 'border-box',
        overflowY: 'auto',
        border: `1px solid ${isRunning ? 'var(--cy)' : isFailed ? 'var(--red)' : isDone ? '#22e5c8' : 'var(--line)'}`
      }}
    >
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          <span style={{ fontSize: 20 }}>{meta.icon}</span>
          <div style={{ minWidth: 0 }}>
            <h3 style={{ fontSize: 14, margin: 0, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {meta.name}
            </h3>
            <div style={{ fontSize: 11, color: 'var(--mut)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {meta.role}
            </div>
          </div>
        </div>

        <span
          style={{
            fontSize: 10,
            fontWeight: 700,
            color: statusColor,
            border: `1px solid ${statusColor}66`,
            background: `${statusColor}18`,
            padding: '2px 8px',
            borderRadius: 12,
            textTransform: 'uppercase',
            letterSpacing: '0.04em',
            flexShrink: 0
          }}
        >
          {LABEL[state.status] || state.status}
        </span>
      </div>

      {/* Engine */}
      <div
        style={{
          background: 'rgba(0,0,0,0.3)',
          border: '1px solid rgba(255,255,255,0.06)',
          borderRadius: 6,
          padding: '6px 10px',
          fontSize: 11,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        }}
      >
        <span style={{ color: 'var(--mut)' }}>Engine:</span>
        <span style={{ color: 'var(--cy)', fontWeight: 600, fontSize: 11 }}>{meta.engine}</span>
      </div>

      {/* Latest Operation / Log */}
      <div>
        <div style={{ fontSize: 10, color: 'var(--mut)', letterSpacing: '0.06em', textTransform: 'uppercase', marginBottom: 4 }}>
          Live Telemetry & Activity
        </div>
        <div
          className="mono"
          style={{
            background: '#040711',
            border: '1px solid var(--line)',
            borderRadius: 6,
            padding: 8,
            fontSize: 11,
            color: isFailed ? 'var(--red)' : isRunning ? 'var(--cy)' : '#c0d2e5',
            minHeight: 44,
            wordBreak: 'break-word',
            display: 'flex',
            alignItems: 'center'
          }}
        >
          {state.log || (isRunning ? 'Processing workflow step...' : isDone ? 'Step completed successfully.' : 'Standby in swarm queue.')}
        </div>
      </div>

      {/* Capabilities */}
      <div>
        <div style={{ fontSize: 10, color: 'var(--mut)', letterSpacing: '0.06em', textTransform: 'uppercase', marginBottom: 4 }}>
          Agent Operations
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {meta.capabilities.map((c, i) => (
            <div key={i} style={{ fontSize: 11, color: '#a0b3c6', display: 'flex', gap: 6, lineHeight: 1.3 }}>
              <span style={{ color: 'var(--cy)' }}>›</span>
              <span>{c}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Finding Artifact */}
      {meta.sampleArtifact && (
        <div
          style={{
            background: 'rgba(0, 229, 255, 0.04)',
            border: '1px solid rgba(0, 229, 255, 0.15)',
            borderRadius: 6,
            padding: '8px 10px',
            marginTop: 'auto'
          }}
        >
          <div style={{ fontSize: 10, color: 'var(--cy)', fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase', marginBottom: 2 }}>
            Output: {meta.sampleArtifact.type}
          </div>
          <div className="mono" style={{ fontSize: 11, color: '#e0ecf8' }}>
            {meta.sampleArtifact.stats || meta.sampleArtifact.score || meta.sampleArtifact.vector || meta.sampleArtifact.container || meta.sampleArtifact.cwe || meta.sampleArtifact.confidence || meta.sampleArtifact.result || meta.sampleArtifact.verdict || meta.sampleArtifact.action || meta.sampleArtifact.status}
          </div>
        </div>
      )}
    </div>
  );
}
