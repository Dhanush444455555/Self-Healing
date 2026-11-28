import React, { useRef, useEffect } from 'react';

const KC = {
  probe: 'var(--amb)',
  blocked: 'var(--grn)',
  breach: 'var(--red)'
};

export default function RedTeamTerminal({ s }) {
  const e = useRef();

  useEffect(() => {
    const el = e.current && e.current.parentElement;
    if (el) el.scrollTop = el.scrollHeight;
  }, [s.attacks.length]);

  const sc = s.attacks.length ? s.surface : 0;

  return (
    <div className="glass" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <h3 style={{ fontSize: 14 }}>Red-Team Chaos Terminal</h3>
      <div>
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <small style={{ color: 'var(--mut)' }}>Attack surface score</small>
          <b className="mono" style={{ color: sc >= 7 ? 'var(--red)' : 'var(--cy)' }}>
            {sc || '-'} / 10
          </b>
        </div>
        <div className="meter">
          {Array.from({ length: 10 }, (_, i) => (
            <i
              key={i}
              style={
                i < sc
                  ? { background: i >= 6 ? 'var(--red)' : i >= 3 ? 'var(--amb)' : 'var(--cy)' }
                  : undefined
              }
            />
          ))}
        </div>
      </div>
      <div className="term">
        {s.attacks.length ? (
          s.attacks.map(a => (
            <div key={a.id} className="ln">
              <span style={{ color: 'var(--mut)' }}>{a.t}</span>{' '}
              <span style={{ color: KC[a.kind] }}>[{a.kind.toUpperCase()}]</span> {a.name}
              {a.detail && (
                <div style={{ color: 'var(--mut)', paddingLeft: 12 }}>{a.detail}</div>
              )}
            </div>
          ))
        ) : (
          <div className="ln" style={{ color: 'var(--mut)' }}>
            No chaos injected yet. Select a scenario and launch swarm.
          </div>
        )}
        <div ref={e} className="ln">
          <span className="cur" />
        </div>
      </div>
      {s.breach && (
        <div className="breach">
          <div style={{ color: 'var(--red)', fontWeight: 700 }}>Breach Detected</div>
          <div className="mono" style={{ marginTop: 6 }}>
            <span style={{ color: 'var(--mut)' }}>Bypass type: </span>
            {s.breach.bypass}
          </div>
          <div className="mono" style={{ marginTop: 4, wordBreak: 'break-word' }}>
            <span style={{ color: 'var(--mut)' }}>Payload: </span>
            {s.breach.payload}
          </div>
        </div>
      )}
    </div>
  );
}
