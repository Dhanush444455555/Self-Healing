import React, { useState } from 'react';
import { useAegisSwarm } from './hooks/useAegisSwarm';
import { LandingPage, RobotGuidePage, CommandCenterPage } from './pages';

export default function App() {
  const [view, setView] = useState('landing');
  const [tab, setTab] = useState('monitor');

  const swarm = useAegisSwarm((targetTab) => {
    setView('command');
    if (targetTab) setTab(targetTab);
  });

  if (view === 'info') {
    return (
      <RobotGuidePage
        onLaunch={() => setView('command')}
        onHome={() => setView('landing')}
      />
    );
  }

  if (view === 'landing') {
    return (
      <LandingPage
        nodes={swarm.s.nodes}
        onLaunchCommand={() => setView('command')}
        onUpload={() => {
          setView('command');
          setTab('upload');
        }}
        onWatchDemo={() => {
          setView('command');
          swarm.run();
        }}
        onWhatAegisDoes={() => setView('info')}
        onStartJudge={() => {
          setView('command');
          swarm.startJudge();
        }}
      />
    );
  }

  return (
    <CommandCenterPage
      tab={tab}
      setTab={setTab}
      swarm={swarm}
      onViewHome={() => setView('landing')}
      onViewInfo={() => setView('info')}
      onViewUpload={() => setTab('upload')}
    />
  );
}
