import React from 'react';

export default function DiffViewer({ diff }) {
  if (!diff) {
    return <div className="empty">No patch yet.</div>;
  }

  return (
    <div className="glass diff mono">
      {diff.split('\n').map((l, i) => (
        <div
          key={i}
          className={
            l[0] === '+' && l[1] !== '+'
              ? 'a'
              : l[0] === '-' && l[1] !== '-'
              ? 'd'
              : l[0] === '@'
              ? 'h'
              : ''
          }
        >
          {l || ' '}
        </div>
      ))}
    </div>
  );
}
