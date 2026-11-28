import { DIFF, initial } from './constants';

export function apply(s, t, id, msg) {
  const nodes = { ...s.nodes };
  const set = (i, st) => (nodes[i] = { status: st, log: msg || '' });
  const n = {
    ...s,
    nodes,
    logs: [...s.logs, { t: new Date().toLocaleTimeString(), type: t, msg: msg || '' }]
  };

  if (t === 'agent_started') set(id, 'running');
  else if (t === 'agent_completed') set(id, 'done');
  else if (t === 'test_failed') set(id, 'failed');
  else if (t === 'failure_detected') {
    set(id, 'done');
    n.failure = {
      type: 'CWE-77 / OWASP-LLM01',
      cause: 'Delimiter override reaches the prompt unchecked',
      where: 'services/prompt_guard.py:42'
    };
  } else if (t === 'patch_created') {
    set(id, 'done');
    n.diff = DIFF;
  } else if (t === 'regression_completed') set(id, 'done');
  else if (t === 'approval_required') {
    nodes.gatekeeper = { status: 'done', log: '' };
    set(id, 'wait');
    n.needs = true;
  } else if (t === 'release_approved') {
    set('approval', 'done');
    set('live', 'done');
    n.decision = 'approved';
    n.needs = false;
  } else if (t === 'release_rejected') {
    set('approval', 'failed');
    n.decision = 'rejected';
    n.needs = false;
  }
  return n;
}

export const GUIDE = [
  [
    'Hi, I am Aegis',
    'I am an autonomous reliability engineer for AI agents. I test a workflow, find why it broke, fix it safely and prove the fix works before it goes live.',
    '#00e5ff'
  ],
  [
    'Step 1: Recon',
    'First I read your workflow graph, prompts and tool schemas. Then I mark the risky points: tools that can write, external API calls and strict schemas.',
    '#00e5ff'
  ],
  [
    'Step 2: Red-team',
    'Next I attack it with purpose: broken JSON, missing keys, HTTP 429 and 500 errors and prompt injection, all inside a safe sandbox.',
    '#ff2d3d'
  ],
  [
    'Step 3: Trace forensics',
    'When something fails I read every step of the run: thought, tool call, observation and output. I find the exact step that went wrong and name the failure.',
    '#8b5cf6'
  ],
  [
    'Step 4: Patch',
    'Then I write a targeted fix myself: stricter validation, retry and fallback logic, or clearer prompt rules.',
    '#22e5c8'
  ],
  [
    'Step 5: Regression check',
    'I re-test every patch against the full old test suite and the new attacks in isolation, so a fix cannot silently break something else.',
    '#3b82f6'
  ],
  [
    'Step 6: Release gate',
    'I compare pass rate, latency and token cost before and after. I block regressions and show you a clean Git-style diff to approve or reject.',
    '#ffb020'
  ],
  [
    'Step 7: Live dashboard',
    'You can watch all of this live: a node graph, real-time agent logs, fault switches and a before-versus-after view. Inject a fault and watch me fix it.',
    '#00e5ff'
  ],
  [
    'Step 8: Proof in numbers',
    'I report Mean Time to Diagnosis, Patch Pass Rate and Guardrail Catch Rate, so every improvement is backed by numbers.',
    '#22e5c8'
  ],
  [
    'Situation 1: a clean run',
    'If every attack is blocked, I find nothing to fix. The run passes the gatekeeper and is approved, so the workflow ships unchanged.',
    '#22e5c8'
  ],
  [
    'Situation 2: prompt injection',
    'If a hidden instruction breaks a guardrail, I trace it to the exact line, patch it with an input guard, re-test it and ask you to approve.',
    '#ff2d3d'
  ],
  [
    'Situation 3: API faults',
    'If an API returns 429, 500, a timeout, bad JSON or a renamed field, I add retries, fallbacks or strict validation and prove nothing else breaks.',
    '#ffb020'
  ],
  [
    'Situation 4: the fix fails',
    'If my patch fails regression, I try again. After two failed attempts I stop and block the release, so a bad fix never goes live.',
    '#ff2d3d'
  ],
  [
    'Situation 5: you say no',
    'If you reject the patch, nothing goes live. I roll back safely and keep the record for your audit.',
    '#8b5cf6'
  ],
  [
    'Ready to see it?',
    'That is Aegis: test, diagnose, repair and verify before release. Launch the Command Center and watch a break and heal happen live.',
    '#00e5ff'
  ]
];

export const PRE = [
  t => [[0, 2.5 + Math.sin(t * 6) * 0.25], [0, -0.15]],
  () => [[-1.3, 0.3], [0, -0.15]],
  () => [[0, 1], [0, -1]],
  () => [[-2, 0.2], [0, -0.15]],
  () => [[-1.2, 0.15], [-1.2, -0.15]]
];

const GO = id => ['agent_started', id];
const DN = id => ['agent_completed', id];
const APP = ['release_approved', 'approval'];

const BH = [
  GO('intake'),
  DN('intake'),
  GO('recon'),
  DN('recon'),
  GO('redteam'),
  DN('redteam'),
  GO('sandbox'),
  ['test_failed', 'sandbox'],
  GO('forensics'),
  ['failure_detected', 'forensics'],
  GO('patch'),
  ['patch_created', 'patch'],
  GO('regression'),
  ['regression_completed', 'regression'],
  ['approval_required', 'approval']
];

const HP = [
  GO('intake'),
  DN('intake'),
  GO('recon'),
  DN('recon'),
  GO('redteam'),
  DN('redteam'),
  GO('sandbox'),
  DN('sandbox'),
  GO('gatekeeper'),
  ['approval_required', 'approval'],
  APP
];

const RL = [
  ...BH.slice(0, 12),
  GO('regression'),
  ['test_failed', 'regression'],
  GO('patch'),
  ['patch_created', 'patch'],
  GO('regression'),
  ['test_failed', 'regression'],
  ['test_failed', 'gatekeeper']
];

export const FR = evs => {
  let s = initial();
  const o = [s.nodes];
  evs.forEach(([t, id]) => {
    s = apply(s, t, id, '');
    o.push(s.nodes);
  });
  return o;
};

export const CIN = [
  { ev: [...BH, APP], foc: 4.5, z: 14, cap: 'The whole loop: break, diagnose, heal, verify' },
  { ev: BH.slice(0, 5), foc: 1, z: 7, cap: 'Recon maps the risky points of the workflow' },
  { ev: BH.slice(0, 8), foc: 2.7, z: 7, cap: 'A red-team attack lands inside the sandbox' },
  { ev: BH.slice(0, 10), foc: 3.8, z: 7, cap: 'Forensics pinpoints the exact failing step' },
  { ev: BH.slice(0, 12), foc: 4.8, z: 7, cap: 'The patch agent writes the fix' },
  { ev: BH.slice(0, 14), foc: 5.8, z: 7, cap: 'The regression sandbox re-tests everything' },
  { ev: BH, foc: 7.6, z: 7, cap: 'The gatekeeper pauses and waits for a human' },
  { ev: [...BH, APP], foc: 4.5, z: 14, cap: 'Every step streams live to the dashboard' },
  { ev: [...BH, APP], foc: 4.5, z: 14, cap: 'Every run feeds the reliability numbers' },
  { ev: HP, foc: 4.5, z: 14, cap: 'Situation: a clean run, nothing to fix' },
  { ev: [...BH, APP], foc: 4.5, z: 14, cap: 'Situation: prompt injection is blocked, then healed' },
  { ev: [...BH, APP], foc: 4.5, z: 14, cap: 'Situation: an API fault is retried, then healed' },
  { ev: RL, foc: 5.5, z: 11, cap: 'Situation: the fix fails twice and the release is blocked' },
  { ev: [...BH, ['release_rejected', 'approval']], foc: 6.5, z: 11, cap: 'Situation: a human rejects the patch, safe rollback' },
  { ev: HP, foc: 4.5, z: 14, cap: 'Ready when you are' }
];

export const INFO = [
  [
    'Recon and Dependency Mapping',
    'Reads the workflow graph, prompts and tool schemas, then marks the risky points: tools that can write, external API calls and strict schemas.',
    '#00e5ff'
  ],
  [
    'Red-Team and Chaos Testing',
    'Builds targeted attacks instead of random inputs: broken JSON, missing keys, HTTP 429 and 500 errors, and prompt injection, all inside the sandbox.',
    '#ff2d3d'
  ],
  [
    'Trace Forensics',
    'Studies every step of a run (thought, tool call, observation, output), finds the exact step that went wrong and names the failure.',
    '#8b5cf6'
  ],
  [
    'Automatic Patch Synthesis',
    'Proposes targeted fixes with no manual work: stricter validation, retry and fallback logic, and clearer system prompt rules.',
    '#22e5c8'
  ],
  [
    'Regression Sandbox',
    'Re-tests every patch against the full old test suite and the new attack cases in isolation, so a fix cannot silently break something else.',
    '#3b82f6'
  ],
  [
    'Release Gatekeeper',
    'Compares pass rate, latency and token cost before and after the patch, blocks regressions, and gives a human a clean Git-style diff to approve.',
    '#ffb020'
  ],
  [
    'Live Break-and-Heal Dashboard',
    'Shows a live node graph, real-time agent logs, fault switches and a before-versus-after view. Inject a fault and watch it get fixed.',
    '#00e5ff'
  ],
  [
    'Reliability Metrics',
    'Reports Mean Time to Diagnosis, Patch Pass Rate and Guardrail Catch Rate, so every improvement is backed by numbers.',
    '#22e5c8'
  ]
];
