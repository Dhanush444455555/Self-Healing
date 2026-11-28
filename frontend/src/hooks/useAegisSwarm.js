import { useState, useRef, useCallback } from 'react';
import { initial, S } from '../services/constants';
import { apply } from '../services/scenarios';
import { analyze, mk } from '../services/rules';

export function useAegisSwarm(onNavigateTab) {
  const [s, setS] = useState(initial);
  const [sel, setSel] = useState(null);
  const [txt, setTxt] = useState('');
  const [fnd, setFnd] = useState(null);
  const [hist, setHist] = useState([]);
  const [judge, setJudge] = useState(false);
  const [jm, setJm] = useState({});

  const T = useRef([]);
  const mk2 = useRef({});

  const mark = useCallback(ty => {
    const m = mk2.current;
    const n = Date.now();
    if (ty === 'test_failed') m.tf = n;
    if (ty === 'failure_detected' && m.tf) {
      m.mttd = (n - m.tf) / 1000;
      setJm({ mttd: m.mttd });
    }
  }, []);

  const reset = useCallback(() => {
    T.current.forEach(clearTimeout);
    T.current = [];
    setS(initial());
    setSel(null);
  }, []);

  const run = useCallback(() => {
    reset();
    if (onNavigateTab) onNavigateTab('monitor');
    let t = 0;
    S.forEach(([d, ty, id, m]) => {
      t += d;
      T.current.push(
        setTimeout(() => {
          mark(ty);
          setS(p => apply(p, ty, id, m));
        }, t)
      );
    });
  }, [reset, mark, onNavigateTab]);

  const auto = useCallback(() => {
    const a = analyze(txt);
    setFnd(a);
    T.current.forEach(clearTimeout);
    T.current = [];
    setS(initial());
    setSel(null);
    if (!a.hits.length) return;

    const r = a.hits[0].r;
    const ev = a.hits[0].ev;
    const ev4 = ev.slice(0, 4).map(([n, l]) => `line ${n}: ${l}`);
    const seq = [
      [300, 'agent_started', 'intake', `Ingested ${a.n} log lines`],
      [600, 'agent_completed', 'intake'],
      [300, 'agent_started', 'recon', 'Mapping tools mentioned in the log'],
      [700, 'agent_completed', 'recon'],
      [300, 'agent_started', 'redteam', 'Replaying detected failure patterns'],
      [700, 'agent_completed', 'redteam'],
      [300, 'agent_started', 'sandbox', 'Re-checking failing step (simulated)'],
      [800, 'test_failed', 'sandbox', `${ev.length} matching log line(s)`],
      [400, 'agent_started', 'forensics', 'Reading evidence'],
      [
        800,
        'failure_detected',
        'forensics',
        r.type + ' - ' + r.cwe,
        {
          failure: {
            type: r.type + ' (' + r.cwe + ')',
            cause: r.cause,
            where: r.file,
            sev: r.sev,
            fix: r.fix,
            evidence: ev4
          }
        }
      ],
      [400, 'agent_started', 'patch', 'Building patch from fix template'],
      [800, 'patch_created', 'patch', 'Patch created', { diff: mk(r) }],
      [400, 'agent_started', 'regression', 'Rule check on patch (simulated)'],
      [900, 'regression_completed', 'regression', 'Rule check passed. Real sandbox verification needs the backend.'],
      [400, 'approval_required', 'approval', 'Waiting for human approval']
    ];

    let t = 0;
    seq.forEach(([d, ty, id, m, x]) => {
      t += d;
      T.current.push(
        setTimeout(() => {
          mark(ty);
          setS(p => ({ ...apply(p, ty, id, m), ...(x || {}) }));
        }, t)
      );
    });

    if (onNavigateTab) onNavigateTab('monitor');
  }, [txt, mark, onNavigateTab]);

  const decide = useCallback((decisionKey) => {
    const m = mk2.current;
    setHist(h => [
      ...h,
      {
        mttd: m.mttd ?? null,
        ok: decisionKey === 'release_approved',
        blocked: s.nodes.regression.status === 'done'
      }
    ]);
    mk2.current = {};
    setS(p => apply(p, decisionKey, 'approval', 'Decision recorded (simulated)'));
  }, [s.nodes.regression.status]);

  const startJudge = useCallback(() => {
    setJudge(true);
    setJm({});
    mk2.current = {};
    run();
  }, [run]);

  return {
    s,
    setS,
    sel,
    setSel,
    txt,
    setTxt,
    fnd,
    setFnd,
    hist,
    judge,
    setJudge,
    jm,
    run,
    reset,
    auto,
    decide,
    startJudge
  };
}
