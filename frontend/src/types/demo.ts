export type SceneId = 'ready' | 'failure' | 'repair' | 'verify' | 'recovery';

export type StageId = 'recon' | 'analyze' | 'heal' | 'verify';

export interface StageInfo {
  id: StageId;
  name: string;
  stepNumber: string;
  shortDesc: string;
  detail: string;
  agentRole: string;
  metrics: string;
}

export interface DemoState {
  scene: SceneId;
  stage: StageId;
  isRunning: boolean;
  isCompleted: boolean;
  headline: string;
  subheadline: string;
  errorDetail?: string;
  accentColor: string; // hex
  ambientColor: string; // hex
  shieldColor: string; // hex
  networkColor: string; // hex
  activeNodeId?: string;
  progressPercent: number;
}

export interface ActivityLog {
  id: string;
  time: string;
  type: 'info' | 'warn' | 'error' | 'success' | 'repair';
  message: string;
}

export interface DiagnosticReport {
  timestamp: string;
  failureType: string;
  cwe: string;
  affectedFile: string;
  rootCause: string;
  synthesisEngine: string;
  diff: string;
  beforeMetrics: {
    passRate: number;
    latencyMs: number;
    tokenCost: number;
  };
  afterMetrics: {
    passRate: number;
    latencyMs: number;
    tokenCost: number;
  };
  mttdSeconds: number;
  regressionCount: number;
}
