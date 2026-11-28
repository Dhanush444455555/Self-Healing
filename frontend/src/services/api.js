/**
 * Aegis Backend Service Client
 * Supports REST endpoints and WebSocket live streaming
 */

const API_BASE = '/api';

export async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) return null;
    return await res.json();
  } catch (e) {
    return null;
  }
}

export async function startDemoRun(scenario = 'recoverable_failure') {
  const res = await fetch(`${API_BASE}/runs/demo`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      scenario,
      target_service: 'financial_assistant_service',
      intensity: 'high'
    })
  });
  if (!res.ok) throw new Error(`Run start failed: ${res.statusText}`);
  return await res.json();
}

export async function approveRun(runId, reviewer = 'SecurityAdmin', comment = 'Approved via Command Center') {
  const res = await fetch(`${API_BASE}/runs/${runId}/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ reviewer, comment })
  });
  return await res.json();
}

export async function rejectRun(runId, reviewer = 'SecurityAdmin', comment = 'Rejected via Command Center') {
  const res = await fetch(`${API_BASE}/runs/${runId}/reject`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ reviewer, comment })
  });
  return await res.json();
}

export function createRunWebSocket(runId, onMessage, onError, onClose) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${protocol}//${window.location.host}/ws/runs/${runId}`;
  const ws = new WebSocket(wsUrl);

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (err) {
      console.warn('Failed to parse WebSocket event:', err);
    }
  };

  if (onError) ws.onerror = onError;
  if (onClose) ws.onclose = onClose;

  return ws;
}
