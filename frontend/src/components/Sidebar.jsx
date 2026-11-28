import React from 'react';

const TABS = [
  ['overview', 'Overview'],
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
        >
          {l}
        </button>
      ))}
    </nav>
  );
}
