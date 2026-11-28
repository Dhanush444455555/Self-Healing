import React from 'react';
import { AGENT_REGISTRY } from '../services/agentMeta';
import { COL, LABEL } from '../services/constants';

const PIPELINE_ORDER = [
  ['intake', 'Intake'],
  ['recon', 'Recon'],
  ['redteam', 'Red-Team'],
  ['prompt_checker', 'Prompt Sentinel'],
  ['sandbox', 'Sandbox'],
  ['forensics', 'Forensics'],
  ['patch', 'Patch'],
  ['regression', 'Regression'],
  ['gatekeeper', 'Gatekeeper'],
  ['approval', 'Approval'],
  ['live', 'Live']
];

export default function AgentPipelineBar({ nodesState, selectedNodeId, onSelectNode }) {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 4,
        overflowX: 'auto',
        scrollbarWidth: 'none',
        msOverflowStyle: 'none',
        padding: '4px 2px',
        marginBottom: 8
      }}
    >
      <style>{`
        .swarm-ribbon::-webkit-scrollbar { display: none; }
      `}</style>
      <div
        className="swarm-ribbon"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          width: '100%',
          justifyContent: 'space-between'
        }}
      >
        {PIPELINE_ORDER.map(([id, shortLabel], index) => {
          const meta = AGENT_REGISTRY[id];
          const state = (nodesState && nodesState[id]) || { status: 'pending' };
          const isRunning = state.status === 'running';
          const isDone = state.status === 'done';
          const isFailed = state.status === 'failed';
          const isWait = state.status === 'wait';
          const isSelected = selectedNodeId === id;

          const color = COL[state.status] || '#3b4a63';

          return (
            <React.Fragment key={id}>
              <button
                onClick={() => onSelectNode(id)}
                style={{
                  flex: 1,
                  minWidth: 70,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 5,
                  padding: '7px 8px',
                  borderRadius: 6,
                  background: isSelected
                    ? 'rgba(0, 229, 255, 0.14)'
                    : isRunning
                    ? 'rgba(0, 229, 255, 0.08)'
                    : 'rgba(10, 17, 40, 0.6)',
                  border: `1px solid ${isSelected ? 'var(--cy)' : isRunning ? 'var(--cy)' : isFailed ? 'var(--red)' : isDone ? 'rgba(34, 229, 200, 0.4)' : 'var(--line)'}`,
                  color: isSelected ? 'var(--cy)' : isRunning ? '#ffffff' : '#b0c2d6',
                  cursor: 'pointer',
                  fontSize: 11,
                  fontWeight: isRunning || isSelected ? 700 : 500,
                  transition: 'all 0.2s ease',
                  whiteSpace: 'nowrap'
                }}
              >
                <span
                  style={{
                    width: 6,
                    height: 6,
                    borderRadius: '50%',
                    background: color,
                    boxShadow: isRunning ? `0 0 8px ${color}` : 'none',
                    flexShrink: 0
                  }}
                />
                <span>{shortLabel}</span>
              </button>
              {index < PIPELINE_ORDER.length - 1 && (
                <span style={{ color: 'rgba(255, 255, 255, 0.15)', fontSize: 10, flexShrink: 0 }}>
                  ›
                </span>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
