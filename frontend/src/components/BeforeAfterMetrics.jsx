import React from 'react';

const BAR = [
  ['Pass rate', '62%', '100%', true, 62, 100],
  ['Latency', '1.9 s', '2.1 s', false, 1.9, 2.1],
  ['Token cost', '1,240', '1,310', false, 1240, 1310]
];

export default function BeforeAfterMetrics({ show }) {
  if (!show) {
    return (
      <div className="empty">
        Before and after numbers appear once a patch has been created.
      </div>
    );
  }

  return (
    <div className="glass">
      <div style={{ color: 'var(--amb)', fontSize: 13 }}>
        Sample values for the simulated demo, not measured. Red is before the patch, green is after.
      </div>
      {BAR.map(([l, b, a, good, nb, na]) => {
        const m = Math.max(nb, na);
        return (
          <div key={l} style={{ margin: '12px 0' }}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <b>{l}</b>
              <span className="mono">
                {b} to <span style={{ color: good ? 'var(--grn)' : 'var(--amb)' }}>{a}</span>
              </span>
            </div>
            <div
              style={{
                height: 7,
                background: '#ff2d3d',
                width: `${(nb / m) * 100}%`,
                borderRadius: 3,
                margin: '4px 0'
              }}
            />
            <div
              style={{
                height: 7,
                background: '#22e5c8',
                width: `${(na / m) * 100}%`,
                borderRadius: 3
              }}
            />
          </div>
        );
      })}
    </div>
  );
}
