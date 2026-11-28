import type { SwarmState, Status, WsMessage } from '../types'

export const NODES = [
  ['intake', 'Workflow Intake'], ['recon', 'Recon Agent'], ['redteam', 'Red-Team Agent'], ['sandbox', 'Safe Sandbox'],
  ['forensics', 'Trace Forensics'], ['patch', 'Patch Agent'], ['regression', 'Regression Sandbox'],
  ['gatekeeper', 'Release Gatekeeper'], ['approval', 'Human Approval'], ['live', 'Live Workflow'],
].map(([id, label]) => ({ id, label }))

export const COL: Record<Status, string> = { pending: '#3b4a63', running: '#00e5ff', done: '#22e5c8', failed: '#ff2d3d', wait: '#ffb020' }
export const LABEL: Record<Status, string> = { pending: 'Pending', running: 'Running', done: 'Completed', failed: 'Failed', wait: 'Awaiting approval' }

export const initial = (): SwarmState => ({
  nodes: Object.fromEntries(NODES.map((n) => [n.id, { status: 'pending' as Status, log: '' }])),
  logs: [], diff: null, failure: null, needs: false, decision: null, done: false,
  attacks: [], breach: null, surface: 1, confidence: null, rationale: null, stack: null, regression: null, compare: null,
})

/**
 * Single reducer used by BOTH the live WebSocket feed and the offline simulator.
 * t = internal event type, id = node id, msg = log line, x = extra fields merged into state.
 */
export function apply(s: SwarmState, t: string, id: string, msg?: string, x?: Record<string, any>): SwarmState {
  const now = Date.now()
  const nodes = { ...s.nodes }
  const set = (i: string, st: Status) => {
    const o = nodes[i]
    if (!o) return
    nodes[i] = { status: st, log: msg || '', t0: st === 'running' ? now : o.t0, ms: st === 'running' ? undefined : o.t0 ? now - o.t0 : o.ms }
  }
  const time = new Date().toLocaleTimeString()
  const n: SwarmState = { ...s, nodes, logs: [...s.logs.slice(-199), { t: time, type: t, msg: msg || '' }] }

  if (t === 'attack') {
    const a = x?.attack
    n.attacks = [...s.attacks, { id: s.attacks.length + 1, t: time, ...a }]
    n.surface = Math.min(10, s.surface + (a.kind === 'breach' ? 3 : 1))
    if (a.kind === 'breach') n.breach = { payload: a.detail || a.name, bypass: a.bypass || a.name }
    return n
  }
  if (t === 'agent_started') set(id, 'running')
  else if (t === 'agent_completed') set(id, 'done')
  else if (t === 'test_failed') set(id, 'failed')
  else if (t === 'failure_detected') {
    set(id, 'done')
    n.failure = { type: 'CWE-77 / OWASP-LLM01', cause: 'Delimiter override reaches the prompt unchecked', where: 'services/prompt_guard.py:42' }
  } else if (t === 'patch_created') set(id, 'done')
  else if (t === 'regression_completed') set(id, 'done')
  else if (t === 'approval_required') { nodes.gatekeeper = { ...nodes.gatekeeper, status: 'done', log: '' }; set(id, 'wait'); n.needs = true }
  else if (t === 'release_approved') { set('approval', 'done'); set('live', 'done'); n.decision = 'approved'; n.needs = false; n.done = true }
  else if (t === 'release_rejected') { set('approval', 'failed'); n.decision = 'rejected'; n.needs = false; n.done = true }
  else if (t === 'run_completed') {
    Object.keys(nodes).forEach((k) => { if (nodes[k].status === 'pending' || nodes[k].status === 'running') set(k, 'done') })
    n.needs = false; n.done = true
  } else if (t === 'run_failed') {
    Object.keys(nodes).forEach((k) => { if (nodes[k].status === 'running') set(k, 'failed') })
    set('gatekeeper', 'failed'); n.decision = 'blocked'; n.needs = false; n.done = true
  }
  if (x) Object.assign(n, x)
  return n
}

export type Ev = [type: string, id: string, msg?: string, extra?: Record<string, any>]

const pick = (o: any, ...k: string[]) => { for (const key of k) if (o?.[key] != null) return o[key]; return undefined }

/** Maps the 16 backend event types onto the internal node/log events. */
export function fromBackend(m: WsMessage): Ev[] {
  const d = m.data || {}, msg = m.message || ''
  switch (m.event_type) {
    case 'RUN_STARTED': return [['agent_started', 'intake', msg || 'Swarm initiated']]
    case 'ANALYSIS_STARTED': return [['agent_completed', 'intake'], ['agent_started', 'recon', msg]]
    case 'SECURITY_TEST_STARTED': {
      const list: any[] = pick(d, 'attacks', 'payloads') || []
      return [['agent_completed', 'recon'], ['agent_started', 'redteam', msg],
        ...list.map((a): Ev => ['attack', 'redteam', undefined, { attack: { name: String(a.name || a.type || a), kind: a.breached ? 'breach' : 'probe', detail: a.payload } }])]
    }
    case 'FAILURE_DETECTED': {
      const payload = pick(d, 'payload', 'captured_payload', 'attack_payload')
      const bypass = pick(d, 'bypass_type', 'bypass', 'attack_type', 'failure_type') || 'Guardrail bypass'
      const extra: Record<string, any> = {}
      const surf = pick(d, 'attack_surface_score', 'surface_score'); if (surf != null) extra.surface = Math.max(1, Math.min(10, Number(surf)))
      return [['attack', 'redteam', msg, { attack: { name: String(bypass), kind: 'breach', detail: payload ? String(payload) : msg, bypass: String(bypass) } }],
        ['agent_completed', 'redteam'], ['test_failed', 'sandbox', msg, extra], ['agent_started', 'forensics', 'Reading execution trace']]
    }
    case 'ROOT_CAUSE_FOUND': return [['failure_detected', 'forensics', msg, { failure: {
      type: String(pick(d, 'failure_type', 'type', 'root_cause') || 'Root cause found'),
      cause: String(pick(d, 'root_cause', 'cause', 'description') || msg),
      where: String(pick(d, 'location', 'file', 'vulnerable_file', 'locus') || 'unknown'),
      cwe: pick(d, 'cwe', 'cwe_id', 'classification'), sev: pick(d, 'severity'),
    }, stack: pick(d, 'stack_trace', 'trace') ?? null }]]
    case 'REPAIR_STARTED': return [['agent_started', 'patch', msg]]
    case 'PATCH_GENERATED': return [['patch_created', 'patch', msg, {
      diff: pick(d, 'unified_diff', 'diff', 'patch') ?? null,
      confidence: pick(d, 'confidence', 'confidence_score') ?? null,
      rationale: pick(d, 'rationale', 'explanation') ?? null,
    }]]
    case 'PATCH_VALIDATED': return [['note', 'patch', msg || 'AST and syntax validated']]
    case 'SANDBOX_STARTED': return [['agent_started', 'regression', msg || 'Sandbox verification started']]
    case 'TESTS_COMPLETED': return [['note', 'regression', msg || 'Security test suite finished']]
    case 'EVALUATION_COMPLETED': {
      const pass = pick(d, 'passed', 'tests_passed'), total = pick(d, 'total', 'tests_total')
      return [['regression_completed', 'regression', msg, pass != null && total ? { regression: { pass: Number(pass), total: Number(total) } } : undefined],
        ['agent_started', 'gatekeeper', 'Comparing pass rate, latency and cost']]
    }
    case 'APPROVAL_REQUIRED': return [['approval_required', 'approval', msg || 'Waiting for human approval']]
    case 'REPAIR_APPROVED': return [['release_approved', 'approval', msg]]
    case 'REPAIR_REJECTED': return [['release_rejected', 'approval', msg]]
    case 'RUN_COMPLETED': return [['run_completed', 'live', msg]]
    case 'RUN_FAILED': return [['run_failed', 'gatekeeper', msg]]
    default: return [['note', 'intake', `${m.event_type}: ${msg}`]]
  }
}
