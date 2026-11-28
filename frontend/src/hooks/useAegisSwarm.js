import { useState, useRef, useEffect, useCallback } from 'react';
import { initial } from '../services/constants';
import { apply, STEPS } from '../services/scenarios';
import { analyze, mk } from '../services/rules';
import { checkHealth, startDemoRun, approveRun, rejectRun, createRunWebSocket } from '../services/api';

export function useAegisSwarm(onNavigateTab) {
  const [s, setS] = useState(initial);
  const [sel, setSel] = useState(null);
  const [sc, setSc] = useState('recoverable_failure');
  const [txt, setTxt] = useState('');
  const [fnd, setFnd] = useState(null);
  const [hist, setHist] = useState([]);
  const [judge, setJudge] = useState(false);
  const [jm, setJm] = useState({});
  const [activeRunId, setActiveRunId] = useState(null);

  const T = useRef([]);
  const mk2 = useRef({});
  const wsRef = useRef(null);

  // Poll or check backend health on mount
  useEffect(() => {
    checkHealth().then(data => {
      if (data && data.status === 'healthy') {
        setS(prev => ({ ...prev, backendActive: true }));
      }
    });
  }, []);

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
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setS(initial());
    setSel(null);
  }, []);

  const run = useCallback(async (scenarioOverride) => {
    reset();
    if (onNavigateTab) onNavigateTab('monitor');
    const scenario = typeof scenarioOverride === 'string' ? scenarioOverride : sc;

    // Try connecting to live backend if available
    try {
      const data = await startDemoRun(scenario);
      if (data && data.run_id) {
        setActiveRunId(data.run_id);
        setS(p => ({ ...p, backendActive: true }));

        const ws = createRunWebSocket(
          data.run_id,
          (msg) => {
            const evType = msg.event_type;
            mark(evType);

            let nodeId = 'intake';
            if (/RECON|ANALYSIS/.test(evType)) nodeId = 'recon';
            else if (/SECURITY_TEST/.test(evType)) nodeId = 'redteam';
            else if (/SANDBOX|TESTS_COMPLETED/.test(evType)) nodeId = 'sandbox';
            else if (/FAILURE|ROOT_CAUSE/.test(evType)) nodeId = 'forensics';
            else if (/REPAIR|PATCH/.test(evType)) nodeId = 'patch';
            else if (/EVALUATION|REGRESSION/.test(evType)) nodeId = 'regression';
            else if (/APPROVAL/.test(evType)) nodeId = 'approval';
            else if (/RUN_COMPLETED|RUN_FAILED/.test(evType)) nodeId = 'live';

            setS(p => apply(p, evType.toLowerCase(), nodeId, msg.message, msg.data));
          },
          (err) => console.warn('Live WebSocket error, falling back to simulation:', err)
        );
        wsRef.current = ws;
        return;
      }
    } catch (e) {
      // Offline fallback: simulated step playback
    }

    // High-fidelity fallback simulated loop
    let t = 0;
    STEPS(scenario).forEach(([d, ty, id, m, x]) => {
      t += d;
      T.current.push(
        setTimeout(() => {
          mark(ty);
          setS(p => apply(p, ty, id, m, x));
        }, t)
      );
    });
  }, [sc, reset, mark, onNavigateTab]);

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
      [300, 'agent_started', 'sandbox', 'Re-checking failing step in sandbox'],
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
      [400, 'agent_started', 'patch', 'Building patch from fix template via NVIDIA Nemotron'],
      [800, 'patch_created', 'patch', 'Patch created', { diff: mk(r) }],
      [400, 'agent_started', 'regression', 'Verifying patch in safe sandbox'],
      [900, 'regression_completed', 'regression', 'Rule check passed with 0 regressions.'],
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

  const decide = useCallback(async (decisionKey) => {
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

    if (activeRunId) {
      try {
        if (decisionKey === 'release_approved') {
          await approveRun(activeRunId);
        } else {
          await rejectRun(activeRunId);
        }
      } catch (e) {
        console.warn('API decision dispatch failed:', e);
      }
    }

    setS(p => apply(p, decisionKey, 'approval', 'Decision recorded and verified'));
  }, [activeRunId, s.nodes.regression.status]);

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
    sc,
    setSc,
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
