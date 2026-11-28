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

export const api = {
  health: checkHealth,
  startDemoRun,
  approve: (id, body) => approveRun(id, body?.reviewer, body?.comment),
  reject: (id, body) => rejectRun(id, body?.reviewer, body?.reason || body?.comment),
  uploadProject: (file, onProgress) => {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const fd = new FormData();
      fd.append('file', file);
      xhr.open('POST', '/api/upload-project');
      if (xhr.upload && onProgress) {
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable) {
            onProgress(Math.round((e.loaded / e.total) * 100));
          }
        };
      }
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try { resolve(JSON.parse(xhr.responseText)); } catch { reject(new Error('Invalid JSON')); }
        } else {
          try {
            const err = JSON.parse(xhr.responseText);
            reject(new Error(err.detail || `Upload failed ${xhr.status}`));
          } catch {
            reject(new Error(`Upload failed ${xhr.status}`));
          }
        }
      };
      xhr.onerror = () => reject(new Error('Network error during upload'));
      xhr.send(fd);
    });
  },
  analyzeProject: async (projectId, scenario = 'recoverable_failure') => {
    const res = await fetch(`/api/projects/${projectId}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario })
    });
    if (!res.ok) throw new Error(`Analysis start failed: ${res.statusText}`);
    return await res.json();
  },
  getProject: async (projectId) => {
    const res = await fetch(`/api/projects/${projectId}`);
    if (!res.ok) throw new Error(`Project query failed: ${res.statusText}`);
    return await res.json();
  },
  listProjects: async () => {
    const res = await fetch('/api/projects');
    return await res.json();
  }
};
