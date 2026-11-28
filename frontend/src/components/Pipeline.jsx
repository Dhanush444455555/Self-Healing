import React from 'react';
import { STG, COL, WORD } from '../services/constants';

export default function Pipeline({ nodes, onSelect }) {
  return (
    <div className="pipe">
      {STG.map(([id, label], i) => {
        const n = nodes[id] || { status: 'pending' };
        return (
          <React.Fragment key={id}>
            <button
              className={`stg ${n.status}`}
              onClick={() => onSelect(id)}
              style={{ textAlign: 'left', color: 'inherit' }}
            >
              <b>{label}</b>
              <small style={{ color: COL[n.status] }}>{WORD[n.status]}</small>
              <span className="lat">
                {n.ms != null ? `${n.ms} ms` : n.status === 'running' ? '...' : '- ms'}
              </span>
            </button>
            {i < 7 && <span className="arr">&rsaquo;</span>}
          </React.Fragment>
        );
      })}
    </div>
  );
}
