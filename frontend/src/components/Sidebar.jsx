import React from 'react';

const TABS = [
  ['overview', 'Overview'],
  ['upload', 'ZIP Upload'],
  ['prompts', '📚 Prompt Library'],
  ['hallucination', '🔬 Hallucination Agent'],
  ['auto', 'Log Autopilot'],
  ['monitor', 'Workflow Monitor'],
  ['healing', 'Self-Healing'],
  ['gate', 'Release Gatekeeper']
];

export default function Sidebar({ activeTab, onSelectTab }) {
  return (
    <nav className="side">
      {TABS.map(([k, l]) => (
        <button
          key={k}
          className={activeTab === k ? 'on' : ''}
          onClick={() => onSelectTab(k)}
          style={k === 'upload' ? { borderColor: 'var(--cy)', color: activeTab === 'upload' ? '#000' : 'var(--cy)' } : undefined}
        >
          {k === 'upload' ? `📁 ${l}` : l}
        </button>
      ))}
    </nav>
  );
}
