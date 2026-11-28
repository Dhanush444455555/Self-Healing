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
  },
  askExplainableAI: async (question, projectId = null, context = {}) => {
    const res = await fetch('/api/explainable-ai/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, project_id: projectId, context })
    });
    if (!res.ok) throw new Error(`Explainable AI error: ${res.statusText}`);
    return await res.json();
  },
  getProjectIssues: async (projectId, runId = null) => {
    const q = runId ? `?run_id=${encodeURIComponent(runId)}` : '';
    const res = await fetch(`/api/projects/${projectId}/issues${q}`);
    if (!res.ok) throw new Error(`Failed to fetch issues: ${res.statusText}`);
    return await res.json();
  },
  explainIssue: async (projectId, issueId) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/explain`, { method: 'POST' });
    if (!res.ok) throw new Error(`Explain failed: ${res.statusText}`);
    return await res.json();
  },
  recommendIssue: async (projectId, issueId) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/recommend`, { method: 'POST' });
    if (!res.ok) throw new Error(`Recommend failed: ${res.statusText}`);
    return await res.json();
  },
  getIssueDiff: async (projectId, issueId) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/diff`);
    if (!res.ok) throw new Error(`Diff fetch failed: ${res.statusText}`);
    return await res.json();
  },
  approveIssue: async (projectId, issueId, body = {}) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Approve failed: ${res.statusText}`);
    return data;
  },
  rejectIssue: async (projectId, issueId, body = {}) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/reject`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Reject failed: ${res.statusText}`);
    return data;
  },
  requestAlternative: async (projectId, issueId, feedback) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/alternative`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reviewer: 'Developer', feedback })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Alternative request failed: ${res.statusText}`);
    return data;
  },
  approveSelectedIssues: async (projectId, issueIds, reviewer = 'Developer') => {
    const res = await fetch(`/api/projects/${projectId}/issues/approve-selected`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reviewer, issue_ids: issueIds })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Batch approve failed: ${res.statusText}`);
    return data;
  },
  getApprovalStatus: async (projectId) => {
    const res = await fetch(`/api/projects/${projectId}/approval-status`);
    if (!res.ok) throw new Error(`Status fetch failed: ${res.statusText}`);
    return await res.json();
  },
  askIssueAI: async (projectId, issueId, question) => {
    const res = await fetch(`/api/projects/${projectId}/issues/${issueId}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Ask AI failed: ${res.statusText}`);
    return data;
  },
  exportRepairedUrl: (projectId) => `/api/projects/${projectId}/export-repaired`
};
