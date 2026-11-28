import React from 'react';

export function Ring({ v, l, c }) {
  return (
    <div className="glass card" style={{ textAlign: 'center' }}>
      <svg
        width="110"
        height="110"
        viewBox="0 0 42 42"
        role="img"
        aria-label={`${l} ${Math.round(v)} percent`}
      >
        <circle cx="21" cy="21" r="16" fill="none" stroke="#1b2a44" strokeWidth="4" />
        <circle
          cx="21"
          cy="21"
          r="16"
          fill="none"
          stroke={c}
          strokeWidth="4"
          strokeDasharray={`${v * 1.005} 100.5`}
          transform="rotate(-90 21 21)"
          strokeLinecap="round"
        />
        <text x="21" y="24" textAnchor="middle" fill="#d8e6f2" fontSize="8">
          {Math.round(v)}%
        </text>
      </svg>
      <div>
        <small>{l}</small>
      </div>
    </div>
  );
}

export default function ReliabilityRings({ hist = [] }) {
  const n = hist.length;
  const ms = hist.filter(h => h.mttd != null);
  const avg = ms.length ? ms.reduce((a, h) => a + h.mttd, 0) / ms.length : null;
  const mx = Math.max(1, ...ms.map(h => h.mttd));

  return (
    <>
      <h2>Reliability overview</h2>
      <div style={{ color: 'var(--amb)', fontSize: 13 }}>
        Computed from the simulated runs in this session. Connect the backend for real metrics.
      </div>
      {n ? (
        <>
          <div className="cards">
            <div className="glass card" style={{ textAlign: 'center' }}>
              <small>Mean time to diagnosis</small>
              <div>{avg != null ? `${avg.toFixed(1)} s` : '-'}</div>
            </div>
            <Ring
              v={(hist.filter(h => h.ok).length / n) * 100}
              l="Patch pass rate (approved)"
              c="#22e5c8"
            />
            <Ring
              v={(hist.filter(h => h.blocked).length / n) * 100}
              l="Guardrail catch rate"
              c="#00e5ff"
            />
          </div>
          <div className="glass">
            <h3 style={{ fontSize: 14, marginBottom: 10 }}>Time to diagnosis per run</h3>
            <div
              className="row"
              style={{ justifyContent: 'flex-start', alignItems: 'flex-end', height: 120 }}
            >
              {hist.map((h, i) => (
                <div
                  key={i}
                  title={h.mttd != null ? `${h.mttd.toFixed(1)} s` : 'no data'}
                  style={{
                    width: 26,
                    height: `${h.mttd != null ? (h.mttd / mx) * 100 : 4}%`,
                    background: h.ok ? '#22e5c8' : '#ff2d3d',
                    borderRadius: 3
                  }}
                />
              ))}
            </div>
            <small style={{ color: 'var(--mut)' }}>
              Green: approved. Red: rejected. {n} run(s).
            </small>
          </div>
        </>
      ) : (
        <div className="empty">
          No completed runs yet. Start Judge mode or Inject fault, then approve or reject the patch.
        </div>
      )}
    </>
  );
}
