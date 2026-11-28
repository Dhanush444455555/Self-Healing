import { useState, useRef, useCallback, useEffect } from 'react';
import { DemoState, SceneId, StageId, ActivityLog, DiagnosticReport, StageInfo } from '../types/demo';

export const STAGES: StageInfo[] = [
  {
    id: 'recon',
    name: 'Recon',
    stepNumber: '01',
    shortDesc: 'Automated workflow & dependency mapping',
    detail: 'Inspects tool schema declarations, prompt boundaries, and external network dependencies for security vulnerabilities.',
    agentRole: 'Reconnaissance & Static Analysis Agent',
    metrics: '8 tool endpoints mapped • 0 critical boundaries exposed'
  },
  {
    id: 'analyze',
    name: 'Analyze',
    stepNumber: '02',
    shortDesc: 'Trace forensics & defect isolation',
    detail: 'Detects runtime crashes, schema drift, rate limit bursts, and prompt injection attacks in safe execution sandbox.',
    agentRole: 'Red-Team Chaos & Trace Forensics Agent',
    metrics: 'Root Cause: CWE-1287 Schema Drift (KeyError: price)'
  },
  {
    id: 'heal',
    name: 'Heal',
    stepNumber: '03',
    shortDesc: 'Autonomous patch synthesis via Nemotron',
    detail: 'Synthesizes defensive code patches, input sanitizers, and fallback retry loops with zero human intervention.',
    agentRole: 'Code Repair & Guardrail Synthesis Agent',
    metrics: 'Synthesized defensive fallback wrapper in 310 ms'
  },
  {
    id: 'verify',
    name: 'Verify',
    stepNumber: '04',
    shortDesc: 'Sandboxed regression check & release gate',
    detail: 'Executes the full test suite and new attack cases in an isolated container to ensure 0 silent regressions before promotion.',
    agentRole: 'Regression Sandbox & Release Gatekeeper',
    metrics: '48/48 test cases verified • 0 regressions'
  }
];

const SCENE_CONFIGS: Record<SceneId, Omit<DemoState, 'isRunning' | 'isCompleted' | 'progressPercent'>> = {
  ready: {
    scene: 'ready',
    stage: 'recon',
    headline: 'AI SYSTEM READY',
    subheadline: 'Aegis reliability monitor active • All agent nodes operational',
    accentColor: '#00f0ff',
    ambientColor: '#003b52',
    shieldColor: '#00e5ff',
    networkColor: '#00f0ff'
  },
  failure: {
    scene: 'failure',
    stage: 'analyze',
    headline: 'FAILURE DETECTED',
    subheadline: 'API schema mismatch detected in financial assistant tool pipeline',
    errorDetail: 'CWE-1287: KeyError: "price" field missing from upstream endpoint',
    accentColor: '#ff2d3d',
    ambientColor: '#4a0b12',
    shieldColor: '#ff2d3d',
    networkColor: '#ff3b4e',
    activeNodeId: 'node-3'
  },
  repair: {
    scene: 'repair',
    stage: 'heal',
    headline: 'GENERATING PATCH',
    subheadline: 'Autonomous repair agent synthesizing defensive boundary adapter via NVIDIA Nemotron',
    errorDetail: 'Synthesizing defensive fallback wrapper: resp.get("price", resp.get("amount"))',
    accentColor: '#a855f7',
    ambientColor: '#2b0947',
    shieldColor: '#c084fc',
    networkColor: '#a855f7',
    activeNodeId: 'node-3'
  },
  verify: {
    scene: 'verify',
    stage: 'verify',
    headline: 'REGRESSION TEST PASSED',
    subheadline: 'Validating patch in safe sandbox: 48/48 regression tests passing with 0 side effects',
    accentColor: '#22e5c8',
    ambientColor: '#05332c',
    shieldColor: '#22e5c8',
    networkColor: '#22e5c8'
  },
  recovery: {
    scene: 'recovery',
    stage: 'verify',
    headline: 'SYSTEM RECOVERED',
    subheadline: 'Reliability restored: Self-healing cycle completed successfully in 0.31s',
    accentColor: '#10b981',
    ambientColor: '#042f20',
    shieldColor: '#10b981',
    networkColor: '#10b981'
  }
};

export const SAMPLE_REPORT: DiagnosticReport = {
  timestamp: new Date().toLocaleTimeString(),
  failureType: 'Schema / API Drift',
  cwe: 'CWE-1287',
  affectedFile: 'tools/api_client.py',
  rootCause: 'External provider changed response key from "price" to "amount". The downstream agent failed with unhandled KeyError.',
  synthesisEngine: 'NVIDIA Nemotron 3.5 Lightning (Self-Correction Loop)',
  diff: `--- a/tools/api_client.py
+++ b/tools/api_client.py
@@ -38,5 +38,10 @@
 def read_price(resp: dict):
-    return resp["price"]
+    # AEGIS AUTONOMOUS ADAPTER (NVIDIA NEMOTRON)
+    value = resp.get("price", resp.get("amount"))
+    if value is None:
+        raise ValueError("schema drift: price field missing")
+    return value`,
  beforeMetrics: {
    passRate: 62,
    latencyMs: 1900,
    tokenCost: 1240
  },
  afterMetrics: {
    passRate: 100,
    latencyMs: 2100,
    tokenCost: 1310
  },
  mttdSeconds: 0.31,
  regressionCount: 0
};

export function useReliabilityDemo() {
  const [state, setState] = useState<DemoState>({
    ...SCENE_CONFIGS.ready,
    isRunning: false,
    isCompleted: false,
    progressPercent: 0
  });

  const [logs, setLogs] = useState<ActivityLog[]>([
    {
      id: 'log-0',
      time: new Date().toLocaleTimeString(),
      type: 'info',
      message: 'Aegis Core Engine initialized. Autonomous reliability loop armed.'
    }
  ]);

  const [isReportOpen, setIsReportOpen] = useState(false);
  const [selectedStage, setSelectedStage] = useState<StageInfo | null>(null);

  const timerRef = useRef<NodeJS.Timeout[]>([]);

  const addLog = useCallback((type: ActivityLog['type'], message: string) => {
    setLogs(prev => [
      ...prev.slice(-49),
      {
        id: `log-${Date.now()}-${Math.random()}`,
        time: new Date().toLocaleTimeString(),
        type,
        message
      }
    ]);
  }, []);

  const clearTimers = useCallback(() => {
    timerRef.current.forEach(clearTimeout);
    timerRef.current = [];
  }, []);

  const resetDemo = useCallback(() => {
    clearTimers();
    setState({
      ...SCENE_CONFIGS.ready,
      isRunning: false,
      isCompleted: false,
      progressPercent: 0
    });
    addLog('info', 'Demo reset. Shield and network returned to nominal monitoring.');
  }, [clearTimers, addLog]);

  const startDemo = useCallback(() => {
    clearTimers();
    addLog('info', 'Executing reliability demo: injecting chaos test into agent pipeline...');

    // Scene 1: Ready -> Recon (0s - 3s)
    setState(prev => ({
      ...SCENE_CONFIGS.ready,
      isRunning: true,
      isCompleted: false,
      progressPercent: 10
    }));

    // Scene 2: Failure Detected (3.5s)
    const t1 = setTimeout(() => {
      setState(prev => ({
        ...SCENE_CONFIGS.failure,
        isRunning: true,
        isCompleted: false,
        progressPercent: 35
      }));
      addLog('error', 'ALERT: Tool API returned schema mismatch (KeyError: price). Shield breach alert.');
    }, 3500);

    // Scene 3: AI Repair / Patch Generation (7.0s)
    const t2 = setTimeout(() => {
      setState(prev => ({
        ...SCENE_CONFIGS.repair,
        isRunning: true,
        isCompleted: false,
        progressPercent: 65
      }));
      addLog('repair', 'FORENSICS: Root cause identified (CWE-1287). Synthesizing patch via NVIDIA Nemotron...');
    }, 7000);

    // Scene 4: Verification / Regression check (10.5s)
    const t3 = setTimeout(() => {
      setState(prev => ({
        ...SCENE_CONFIGS.verify,
        isRunning: true,
        isCompleted: false,
        progressPercent: 88
      }));
      addLog('info', 'SANDBOX: Patch applied. Re-running 48 regression unit tests in isolated container...');
    }, 10500);

    // Scene 5: Recovery Complete (14.0s)
    const t4 = setTimeout(() => {
      setState(prev => ({
        ...SCENE_CONFIGS.recovery,
        isRunning: false,
        isCompleted: true,
        progressPercent: 100
      }));
      addLog('success', 'SUCCESS: 0 regressions detected. System fully recovered and verified for production release.');
    }, 14000);

    timerRef.current = [t1, t2, t3, t4];
  }, [clearTimers, addLog]);

  useEffect(() => {
    return () => clearTimers();
  }, [clearTimers]);

  return {
    state,
    logs,
    isReportOpen,
    setIsReportOpen,
    selectedStage,
    setSelectedStage,
    startDemo,
    resetDemo
  };
}
