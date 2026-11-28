import type { Health, Metrics, RagHit, RunSummary, Scenario, ProjectUploadResponse, ProjectAnalyzeResponse, ProjectInfo } from '../types'

export const API_BASE: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
export const WS_BASE: string = import.meta.env.VITE_WS_URL ?? API_BASE.replace(/^http/, 'ws')

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(API_BASE + path, { headers: { 'Content-Type': 'application/json' }, ...init })
  } catch {
    throw new ApiError(0, `Backend unreachable at ${API_BASE}`)
  }
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`
    try {
      const err = await res.json()
      if (err?.detail) msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
    } catch {}
    throw new ApiError(res.status, msg)
  }
  return res.json() as Promise<T>
}
const post = <T,>(path: string, body: unknown) => req<T>(path, { method: 'POST', body: JSON.stringify(body) })

export const api = {
  health: () => req<Health>('/api/health'),
  metrics: () => req<Metrics>('/api/metrics'),
  startDemoRun: (scenario: Scenario, target_service = 'financial_assistant_service', intensity = 'high') =>
    post<{ run_id: string; status: string }>('/api/runs/demo', { scenario, target_service, intensity }),
  startCustomRun: (input: { workflow_name: string; prompt_templates: unknown; tools_declared: unknown; scenario: Scenario }) =>
    post<{ run_id: string; status: string }>('/api/runs', input),
  uploadProject: (file: File, onProgress?: (pct: number) => void): Promise<ProjectUploadResponse> => {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      const fd = new FormData()
      fd.append('file', file)

      xhr.open('POST', `${API_BASE}/api/upload-project`)

      if (xhr.upload && onProgress) {
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable) {
            const pct = Math.round((e.loaded / e.total) * 100)
            onProgress(pct)
          }
        }
      }

      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText))
          } catch {
            reject(new Error('Invalid JSON response from server'))
          }
        } else {
          try {
            const err = JSON.parse(xhr.responseText)
            reject(new Error(err.detail || `Upload failed with status ${xhr.status}`))
          } catch {
            reject(new Error(`Upload failed (${xhr.status})`))
          }
        }
      }

      xhr.onerror = () => reject(new Error('Network error during upload. Ensure backend is running.'))
      xhr.send(fd)
    })
  },
  analyzeProject: (projectId: string, scenario: Scenario = 'recoverable_failure') =>
    post<ProjectAnalyzeResponse>(`/api/projects/${projectId}/analyze`, { scenario }),
  getProject: (projectId: string) => req<ProjectInfo>(`/api/projects/${projectId}`),
  listProjects: () => req<{ projects: any[] }>('/api/projects'),
  runs: (limit = 10, skip = 0) => req<any>(`/api/runs?limit=${limit}&skip=${skip}`),
  run: (id: string) => req<any>(`/api/runs/${id}`),
  traces: (id: string) => req<any>(`/api/runs/${id}/traces`),
  failures: (id: string) => req<any>(`/api/runs/${id}/failures`),
  patches: (id: string) => req<any>(`/api/runs/${id}/patches`),
  tests: (id: string) => req<any>(`/api/runs/${id}/tests`),
  repairs: (id: string) => req<any>(`/api/runs/${id}/repairs`),
  approve: (id: string, body: { reviewer: string; comment: string }) => post<any>(`/api/runs/${id}/approve`, body),
  reject: (id: string, body: { reviewer: string; reason: string }) => post<any>(`/api/runs/${id}/reject`, body),
  ragSearch: (query: string, top_k = 5) => post<any>('/api/rag/search', { query, collection: 'failure_memory', top_k }),
  ragStatus: () => req<any>('/api/rag/status'),
  ragCollections: () => req<any>('/api/rag/collections'),
  dbStatus: () => req<any>('/api/database/status'),
}

/** Backends return either a bare array or an envelope; normalise both. */
export function toList<T = any>(v: any, ...keys: string[]): T[] {
  if (Array.isArray(v)) return v
  for (const k of [...keys, 'items', 'results', 'runs', 'data']) if (Array.isArray(v?.[k])) return v[k]
  return []
}
export const asRuns = (v: any): RunSummary[] => toList<RunSummary>(v, 'runs')
export const asHits = (v: any): RagHit[] => toList<RagHit>(v, 'results', 'matches', 'hits')
