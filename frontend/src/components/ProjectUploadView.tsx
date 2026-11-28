import React, { useState, useRef, useCallback, useEffect } from 'react'
import {
  UploadCloud, FileArchive, CheckCircle2, AlertTriangle, X,
  Play, FolderTree, ShieldCheck, FileCode, RefreshCw, Download,
  ChevronDown, ChevronUp, Eye, ThumbsUp, ThumbsDown, Loader2,
  Cpu, Bug, Wrench, ClipboardCheck, PackageCheck
} from 'lucide-react'

// ── API helpers ──────────────────────────────────────────────────────────────

const BASE = '/api'

async function apiPost(path: string, body?: object) {
  const r = await fetch(BASE + path, {
    method: 'POST',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }))
    throw new Error(err.detail || `HTTP ${r.status}`)
  }
  return r.json()
}

async function apiGet(path: string) {
  const r = await fetch(BASE + path)
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return r.json()
}

function uploadZip(file: File, onProgress: (p: number) => void): Promise<any> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const fd = new FormData()
    fd.append('file', file)
    xhr.open('POST', BASE + '/upload-project')
    if (xhr.upload && onProgress)
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100))
      }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try { resolve(JSON.parse(xhr.responseText)) }
        catch { reject(new Error('Invalid JSON response')) }
      } else {
        try { reject(new Error(JSON.parse(xhr.responseText).detail || `Upload failed ${xhr.status}`)) }
        catch { reject(new Error(`Upload failed ${xhr.status}`)) }
      }
    }
    xhr.onerror = () => reject(new Error('Network error during upload'))
    xhr.send(fd)
  })
}

// ── Types ─────────────────────────────────────────────────────────────────────

type WorkflowStep = 'upload' | 'analyzing' | 'review' | 'patching' | 'validation' | 'export'

interface UploadResult {
  project_id: string
  filename: string
  file_size_bytes: number
  extracted_files_count: number
  extraction_status: string
  detected_entrypoints: string[]
  file_tree: string[]
}

interface Issue {
  issue_id: string
  title: string
  category: string
  severity: string
  confidence: string
  file_path: string
  line_number: number | null
  code_snippet: string | null
  explanation: string
  root_cause: string
  evidence: string[]
  suggested_fix: string
  approval_status: string
  solutions?: Solution[]
}

interface Solution {
  solution_id: string
  target_file: string
  original_snippet: string
  patched_snippet: string
  unified_diff: string
  rationale: string
  confidence_score: number
  can_fix: boolean
  cannot_fix_reason?: string
}

interface AnalysisProgress {
  status: string
  message: string
  percent: number
  total_issues?: number
  language?: string
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatBytes(b: number) {
  if (b === 0) return '0 B'
  const k = 1024, sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(b) / Math.log(k))
  return (b / Math.pow(k, i)).toFixed(1) + ' ' + sizes[i]
}

const SEV_COLOR: Record<string, string> = {
  Critical: '#ff4444',
  High: '#ff8800',
  Medium: '#ffcc00',
  Low: '#44aaff',
}

const STEP_LABELS: Record<WorkflowStep, string> = {
  upload: 'Upload',
  analyzing: 'Analyze',
  review: 'Review & Approve',
  patching: 'Apply Patches',
  validation: 'Validate',
  export: 'Download',
}

// ── Main Component ────────────────────────────────────────────────────────────

interface Props {
  onAnalyzeStarted?: (runId: string, projectId: string) => void
  onSwitchToMonitor?: () => void
}

export function ProjectUploadView({ onAnalyzeStarted, onSwitchToMonitor }: Props) {
  // Upload state
  const [file, setFile] = useState<File | null>(null)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState<UploadResult | null>(null)
  const [dragActive, setDragActive] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  // Workflow state
  const [step, setStep] = useState<WorkflowStep>('upload')
  const [error, setError] = useState<string | null>(null)

  // Analysis state
  const [analysisProgress, setAnalysisProgress] = useState<AnalysisProgress | null>(null)
  const [issues, setIssues] = useState<Issue[]>([])
  const [expandedIssue, setExpandedIssue] = useState<string | null>(null)
  const [generatingSolution, setGeneratingSolution] = useState<string | null>(null)

  // Patch / export state
  const [patchResult, setPatchResult] = useState<any>(null)
  const [validation, setValidation] = useState<any>(null)
  const [exportMeta, setExportMeta] = useState<any>(null)
  const [isPatching, setIsPatching] = useState(false)
  const [isExporting, setIsExporting] = useState(false)

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // ── Drag & Drop ──────────────────────────────────────────────────────────

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault(); e.stopPropagation()
    setDragActive(e.type === 'dragenter' || e.type === 'dragover')
  }, [])

  const selectFile = (f: File) => {
    setError(null)
    if (!f.name.toLowerCase().endsWith('.zip')) {
      setError('Only .zip files are accepted.'); return
    }
    if (f.size > 50 * 1024 * 1024) {
      setError('File exceeds 50 MB limit.'); return
    }
    setFile(f)
    setUploadResult(null)
    setUploadProgress(null)
  }

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); e.stopPropagation(); setDragActive(false)
    if (e.dataTransfer.files[0]) selectFile(e.dataTransfer.files[0])
  }, [])

  // ── Upload ───────────────────────────────────────────────────────────────

  const handleUpload = async () => {
    if (!file) return
    setIsUploading(true); setError(null); setUploadProgress(0)
    try {
      const res = await uploadZip(file, setUploadProgress)
      setUploadResult(res)
      setUploadProgress(100)
    } catch (e: any) {
      setError(e.message || 'Upload failed')
      setUploadProgress(null)
    } finally {
      setIsUploading(false)
    }
  }

  // ── Analysis ─────────────────────────────────────────────────────────────

  const startAnalysis = async () => {
    if (!uploadResult) return
    setStep('analyzing')
    setError(null)
    setIssues([])
    setAnalysisProgress({ status: 'running', message: 'Workflow Intake: Ingesting repository…', percent: 10 })

    if (onAnalyzeStarted) {
      onAnalyzeStarted('run_live', uploadResult.project_id)
    }

    try {
      await apiPost(`/projects/${uploadResult.project_id}/analyze-full`)
    } catch (e: any) {
      setError(e.message)
      setStep('upload')
      return
    }

    // Fast real-time polling
    pollRef.current = setInterval(async () => {
      try {
        const data = await apiGet(`/projects/${uploadResult.project_id}/analysis`)
        const prog = data.progress as AnalysisProgress
        setAnalysisProgress(prog)

        if (prog.status === 'completed' || prog.status === 'error') {
          clearInterval(pollRef.current!)
          if (prog.status === 'completed') {
            const issueData = await apiGet(`/projects/${uploadResult.project_id}/issues`)
            setIssues(issueData.issues || [])
            setStep('review')
          } else {
            setError(prog.message)
            setStep('upload')
          }
        }
      } catch { /* retry */ }
    }, 450)
  }

  useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current) }, [])

  // ── Solution generation ──────────────────────────────────────────────────

  const generateSolution = async (issueId: string) => {
    setGeneratingSolution(issueId)
    try {
      const sol = await apiPost(`/projects/${uploadResult!.project_id}/issues/${issueId}/solutions`)
      setIssues(prev => prev.map(i =>
        i.issue_id === issueId ? { ...i, solutions: [...(i.solutions || []), sol] } : i
      ))
    } catch (e: any) {
      setError(`Solution generation failed: ${e.message}`)
    } finally {
      setGeneratingSolution(null)
    }
  }

  const approveIssue = async (issueId: string) => {
    try {
      await apiPost(`/projects/${uploadResult!.project_id}/issues/${issueId}/approve`, { approved_by: 'developer' })
      setIssues(prev => prev.map(i => i.issue_id === issueId ? { ...i, approval_status: 'approved' } : i))
    } catch (e: any) { setError(e.message) }
  }

  const rejectIssue = async (issueId: string) => {
    try {
      await apiPost(`/projects/${uploadResult!.project_id}/issues/${issueId}/reject`, { reviewer: 'developer', reason: 'Rejected by developer' })
      setIssues(prev => prev.map(i => i.issue_id === issueId ? { ...i, approval_status: 'rejected' } : i))
    } catch (e: any) { setError(e.message) }
  }

  const requestAlternative = async (issueId: string) => {
    setGeneratingSolution(issueId)
    try {
      const sol = await apiPost(`/projects/${uploadResult!.project_id}/issues/${issueId}/alternative`)
      setIssues(prev => prev.map(i =>
        i.issue_id === issueId ? { ...i, approval_status: 'pending', solutions: [...(i.solutions || []), sol] } : i
      ))
    } catch (e: any) { setError(e.message) }
    finally { setGeneratingSolution(null) }
  }

  // ── Apply patches ────────────────────────────────────────────────────────

  const applyPatches = async () => {
    setIsPatching(true); setError(null); setStep('patching')
    try {
      const res = await apiPost(`/projects/${uploadResult!.project_id}/apply-patches`)
      setPatchResult(res)
      // Run validation
      const val = await apiGet(`/projects/${uploadResult!.project_id}/validation`)
      setValidation(val)
      setStep('validation')
    } catch (e: any) {
      setError(e.message); setStep('review')
    } finally {
      setIsPatching(false)
    }
  }

  // ── Export ───────────────────────────────────────────────────────────────

  const exportZip = async () => {
    setIsExporting(true); setError(null)
    try {
      const meta = await apiPost(`/projects/${uploadResult!.project_id}/export`)
      setExportMeta(meta)
      setStep('export')
    } catch (e: any) {
      setError(e.message)
    } finally {
      setIsExporting(false)
    }
  }

  const downloadZip = () => {
    window.open(`${BASE}/projects/${uploadResult!.project_id}/download`, '_blank')
  }

  // ── Reset ────────────────────────────────────────────────────────────────

  const reset = () => {
    setFile(null); setUploadResult(null); setUploadProgress(null)
    setStep('upload'); setError(null); setIssues([]); setAnalysisProgress(null)
    setPatchResult(null); setValidation(null); setExportMeta(null)
  }

  // ── Render helpers ───────────────────────────────────────────────────────

  const approvedCount = issues.filter(i => i.approval_status === 'approved').length
  const rejectedCount = issues.filter(i => i.approval_status === 'rejected').length

  // ── Render ───────────────────────────────────────────────────────────────

  return (
    <div style={{ maxWidth: 900, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 20 }}>

      {/* Header */}
      <div>
        <h2 style={{ fontSize: 22, fontWeight: 700, margin: '0 0 6px', display: 'flex', alignItems: 'center', gap: 10 }}>
          <FileArchive size={24} style={{ color: 'var(--cy)' }} />
          AI-Powered Project Repair
        </h2>
        <p style={{ margin: 0, color: 'var(--mut)', fontSize: 13 }}>
          Upload a ZIP → Aegis analyzes with NVIDIA Nemotron → You approve fixes → Download repaired ZIP
        </p>
      </div>

      {/* Workflow progress bar */}
      <div style={{ display: 'flex', gap: 0, borderRadius: 8, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.08)' }}>
        {(Object.keys(STEP_LABELS) as WorkflowStep[]).map((s, idx) => {
          const steps = Object.keys(STEP_LABELS) as WorkflowStep[]
          const currentIdx = steps.indexOf(step)
          const done = idx < currentIdx
          const active = s === step
          return (
            <div key={s} style={{
              flex: 1,
              padding: '8px 4px',
              textAlign: 'center',
              fontSize: 11,
              fontWeight: active ? 700 : 400,
              background: done ? 'rgba(0,200,100,0.15)' : active ? 'rgba(0,240,255,0.15)' : 'rgba(255,255,255,0.03)',
              color: done ? '#00cc77' : active ? 'var(--cy)' : 'var(--mut)',
              borderRight: idx < steps.length - 1 ? '1px solid rgba(255,255,255,0.06)' : 'none',
              transition: 'all 0.3s',
            }}>
              {done ? '✓ ' : active ? '● ' : ''}{STEP_LABELS[s]}
            </div>
          )
        })}
      </div>

      {/* Error */}
      {error && (
        <div className="glass" style={{ padding: '12px 16px', background: 'rgba(255,40,40,0.1)', borderColor: 'var(--red)', display: 'flex', alignItems: 'center', gap: 10 }}>
          <AlertTriangle size={16} color="var(--red)" />
          <span style={{ color: 'var(--red)', fontSize: 13 }}>{error}</span>
          <button onClick={() => setError(null)} style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer' }}><X size={14} /></button>
        </div>
      )}

      {/* ── STEP: Upload ── */}
      {step === 'upload' && (
        <div>
          {/* Drop zone */}
          <div
            className="glass"
            onDragEnter={handleDrag} onDragOver={handleDrag} onDragLeave={handleDrag} onDrop={handleDrop}
            style={{
              padding: '36px 24px',
              borderRadius: 14,
              border: `2px dashed ${dragActive ? 'var(--cy)' : 'rgba(255,255,255,0.15)'}`,
              background: dragActive ? 'rgba(0,240,255,0.04)' : 'rgba(10,16,30,0.6)',
              textAlign: 'center',
              transition: 'all 0.2s',
            }}
          >
            <input ref={inputRef} type="file" accept=".zip,application/zip" style={{ display: 'none' }}
              onChange={e => { if (e.target.files?.[0]) selectFile(e.target.files[0]) }} />
            {!file ? (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 }}>
                <div style={{ width: 60, height: 60, borderRadius: '50%', background: 'rgba(0,240,255,0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--cy)', border: '1px solid rgba(0,240,255,0.3)' }}>
                  <UploadCloud size={28} />
                </div>
                <div>
                  <div style={{ fontSize: 15, fontWeight: 600, color: '#f0f4f8', marginBottom: 4 }}>Drag & drop your project ZIP here</div>
                  <div style={{ color: 'var(--mut)', fontSize: 13 }}>or</div>
                </div>
                <button className="btn" onClick={() => inputRef.current?.click()}>Browse Files</button>
                <div style={{ color: 'var(--mut)', fontSize: 12 }}>Accepts .zip files up to 50 MB</div>
              </div>
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', gap: 14, justifyContent: 'center' }}>
                <FileArchive size={32} style={{ color: 'var(--cy)' }} />
                <div style={{ textAlign: 'left' }}>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>{file.name}</div>
                  <div style={{ color: 'var(--mut)', fontSize: 12 }}>{formatBytes(file.size)} · ZIP Archive</div>
                </div>
                <button onClick={reset} style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer' }}><X size={16} /></button>
              </div>
            )}
          </div>

          {/* Progress bar */}
          {uploadProgress !== null && (
            <div style={{ marginTop: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4, fontSize: 12, color: 'var(--mut)' }}>
                <span>{uploadProgress === 100 ? 'Upload complete' : 'Uploading…'}</span>
                <span>{uploadProgress}%</span>
              </div>
              <div style={{ height: 4, background: 'rgba(255,255,255,0.08)', borderRadius: 2 }}>
                <div style={{ height: '100%', width: `${uploadProgress}%`, background: uploadProgress === 100 ? '#00cc77' : 'var(--cy)', borderRadius: 2, transition: 'width 0.3s' }} />
              </div>
            </div>
          )}

          {/* Upload result */}
          {uploadResult && (
            <div className="glass" style={{ marginTop: 12, padding: 16, background: 'rgba(0,200,100,0.07)', borderColor: '#00cc77' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
                <CheckCircle2 size={16} color="#00cc77" />
                <span style={{ color: '#00cc77', fontWeight: 600 }}>Upload Successful</span>
              </div>
              <div className="mono" style={{ fontSize: 12, color: 'var(--mut)', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '4px 16px' }}>
                <span>Project ID: <b style={{ color: 'var(--cy)' }}>{uploadResult.project_id}</b></span>
                <span>Files: <b style={{ color: '#f0f4f8' }}>{uploadResult.extracted_files_count}</b></span>
                <span>Size: <b style={{ color: '#f0f4f8' }}>{formatBytes(uploadResult.file_size_bytes)}</b></span>
                <span>Status: <b style={{ color: '#00cc77' }}>{uploadResult.extraction_status}</b></span>
              </div>
            </div>
          )}

          {/* Action buttons */}
          <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
            {!uploadResult ? (
              <button className="btn" disabled={!file || isUploading} onClick={handleUpload}>
                {isUploading ? <><Loader2 size={14} className="spin" /> Uploading…</> : <><UploadCloud size={14} /> Upload ZIP</>}
              </button>
            ) : (
              <>
                <button className="btn" onClick={startAnalysis} style={{ background: 'rgba(0,240,255,0.15)', color: 'var(--cy)', borderColor: 'var(--cy)' }}>
                  <Play size={14} /> Start AI Analysis
                </button>
              </>
            )}
            {(file || uploadResult) && <button className="btn" onClick={reset} style={{ color: 'var(--mut)' }}>Reset</button>}
          </div>
        </div>
      )}

      {/* ── STEP: Analyzing ── */}
      {step === 'analyzing' && analysisProgress && (
        <div className="glass" style={{ padding: 28, textAlign: 'center' }}>
          <div style={{ display: 'inline-flex', padding: 12, borderRadius: '50%', background: 'rgba(0,229,255,0.08)', border: '1px solid var(--cy)', marginBottom: 12 }}>
            <Cpu size={32} style={{ color: 'var(--cy)' }} />
          </div>
          <div style={{ fontSize: 16, fontWeight: 700, marginBottom: 4 }}>Autonomous AI Swarm Analysis Active</div>
          <div style={{ color: 'var(--cy)', fontSize: 13, marginBottom: 16, fontWeight: 500 }}>{analysisProgress.message}</div>
          
          {/* Multi-Agent Swarm Tracker */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 8, maxWidth: 820, margin: '0 auto 20px', textAlign: 'left' }}>
            {[
              { id: 'intake', name: 'Intake Agent', icon: '📥', activeAt: 10, desc: 'AST Topology' },
              { id: 'recon', name: 'Recon Agent', icon: '🔍', activeAt: 30, desc: 'Syntax & Security' },
              { id: 'redteam', name: 'Red-Team Agent', icon: '⚡', activeAt: 45, desc: 'Adversarial Fuzzing' },
              { id: 'sentinel', name: 'Prompt Sentinel', icon: '🎯', activeAt: 60, desc: 'Hallucination Audit' },
              { id: 'forensics', name: 'Forensics Agent', icon: '🔬', activeAt: 75, desc: 'Locus & CWE' },
              { id: 'patch', name: 'Patch Agent', icon: '🩹', activeAt: 90, desc: 'Defensive Repair' },
            ].map((ag) => {
              const isDone = (analysisProgress.percent || 0) > ag.activeAt + 15
              const isActive = (analysisProgress.percent || 0) >= ag.activeAt && !isDone
              const isWait = (analysisProgress.percent || 0) < ag.activeAt

              return (
                <div
                  key={ag.id}
                  style={{
                    padding: '8px 10px',
                    borderRadius: 6,
                    background: isActive ? 'rgba(0,229,255,0.12)' : isDone ? 'rgba(34,229,200,0.06)' : 'rgba(255,255,255,0.02)',
                    border: `1px solid ${isActive ? 'var(--cy)' : isDone ? '#22e5c866' : 'rgba(255,255,255,0.06)'}`,
                    transition: 'all 0.3s'
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 2 }}>
                    <span style={{ fontSize: 13 }}>{ag.icon}</span>
                    <span style={{ fontSize: 9, fontWeight: 700, color: isActive ? 'var(--cy)' : isDone ? '#22e5c8' : 'var(--mut)', textTransform: 'uppercase' }}>
                      {isActive ? 'Active' : isDone ? 'Passed' : 'Queue'}
                    </span>
                  </div>
                  <div style={{ fontSize: 11, fontWeight: 600, color: isActive ? '#f0f4f8' : '#8899aa' }}>{ag.name}</div>
                  <div style={{ fontSize: 9, color: 'var(--mut)' }}>{ag.desc}</div>
                </div>
              )
            })}
          </div>

          <div style={{ height: 6, background: 'rgba(255,255,255,0.08)', borderRadius: 3, maxWidth: 500, margin: '0 auto' }}>
            <div style={{ height: '100%', width: `${analysisProgress.percent}%`, background: 'linear-gradient(90deg, #00e5ff, #8b5cf6)', borderRadius: 3, transition: 'width 0.3s ease-out' }} />
          </div>
          <div style={{ color: 'var(--cy)', fontSize: 13, marginTop: 8, fontWeight: 700 }}>{analysisProgress.percent}%</div>
          
          <div style={{ marginTop: 16 }}>
            <div style={{ color: 'var(--mut)', fontSize: 12 }}>
              🤖 Agents are working — stay here to see results when done
            </div>
          </div>
        </div>
      )}

      {/* ── STEP: Review ── */}
      {step === 'review' && (
        <div>
          {/* Summary */}
          <div className="glass" style={{ padding: '14px 20px', marginBottom: 14, display: 'flex', alignItems: 'center', gap: 20, flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Bug size={16} style={{ color: 'var(--red)' }} />
              <span style={{ fontWeight: 600 }}>{issues.length} Issues Found</span>
            </div>
            <div style={{ display: 'flex', gap: 12 }}>
              {(['Critical', 'High', 'Medium', 'Low'] as const).map(sev => {
                const count = issues.filter(i => i.severity === sev).length
                return count > 0 ? (
                  <span key={sev} style={{ fontSize: 12, color: SEV_COLOR[sev] }}>{count} {sev}</span>
                ) : null
              })}
            </div>
            <div style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--mut)' }}>
              ✓ {approvedCount} approved · ✗ {rejectedCount} rejected
            </div>
          </div>

          {/* Issue list */}
          {issues.length === 0 && (
            <div className="glass" style={{ padding: 32, textAlign: 'center' }}>
              <CheckCircle2 size={32} style={{ color: '#00cc77', marginBottom: 10 }} />
              <div style={{ fontWeight: 600 }}>No issues detected</div>
              <div style={{ color: 'var(--mut)', fontSize: 13 }}>The project looks clean. No repairs needed.</div>
            </div>
          )}

          {issues.map(issue => {
            const expanded = expandedIssue === issue.issue_id
            const latestSol = issue.solutions?.[issue.solutions.length - 1]
            return (
              <div key={issue.issue_id} className="glass" style={{
                marginBottom: 10, padding: 0, overflow: 'hidden',
                borderColor: issue.approval_status === 'approved' ? '#00cc77' : issue.approval_status === 'rejected' ? 'var(--red)' : 'rgba(255,255,255,0.1)',
              }}>
                {/* Issue header */}
                <div
                  style={{ padding: '14px 16px', cursor: 'pointer', display: 'flex', alignItems: 'flex-start', gap: 12 }}
                  onClick={() => setExpandedIssue(expanded ? null : issue.issue_id)}
                >
                  <span style={{ width: 8, height: 8, borderRadius: '50%', background: SEV_COLOR[issue.severity] || '#888', flexShrink: 0, marginTop: 5 }} />
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{issue.title}</div>
                    <div style={{ fontSize: 11, color: 'var(--mut)', marginTop: 3 }}>
                      {issue.file_path}{issue.line_number ? `:${issue.line_number}` : ''} ·{' '}
                      <span style={{ color: SEV_COLOR[issue.severity] }}>{issue.severity}</span> ·{' '}
                      {issue.category} · {issue.confidence}
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    {issue.approval_status === 'approved' && <span style={{ fontSize: 11, color: '#00cc77', fontWeight: 600 }}>✓ APPROVED</span>}
                    {issue.approval_status === 'rejected' && <span style={{ fontSize: 11, color: 'var(--red)', fontWeight: 600 }}>✗ REJECTED</span>}
                    {expanded ? <ChevronUp size={14} style={{ color: 'var(--mut)' }} /> : <ChevronDown size={14} style={{ color: 'var(--mut)' }} />}
                  </div>
                </div>

                {/* Expanded details */}
                {expanded && (
                  <div style={{ borderTop: '1px solid rgba(255,255,255,0.07)', padding: '16px 16px 20px' }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
                      <div>
                        <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>EXPLANATION</div>
                        <div style={{ fontSize: 13 }}>{issue.explanation}</div>
                      </div>
                      <div>
                        <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>ROOT CAUSE</div>
                        <div style={{ fontSize: 13 }}>{issue.root_cause}</div>
                      </div>
                    </div>

                    {issue.code_snippet && (
                      <div style={{ marginBottom: 16 }}>
                        <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>PROBLEMATIC CODE</div>
                        <pre className="mono" style={{ background: 'rgba(255,40,40,0.06)', border: '1px solid rgba(255,40,40,0.2)', borderRadius: 6, padding: '10px 12px', fontSize: 12, overflowX: 'auto', margin: 0 }}>
                          {issue.code_snippet}
                        </pre>
                      </div>
                    )}

                    {/* Evidence */}
                    {issue.evidence?.length > 0 && (
                      <div style={{ marginBottom: 16 }}>
                        <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>EVIDENCE</div>
                        {issue.evidence.map((e, i) => (
                          <div key={i} className="mono" style={{ fontSize: 12, color: 'var(--mut)', padding: '2px 0' }}>• {e}</div>
                        ))}
                      </div>
                    )}

                    {/* Solution */}
                    {latestSol ? (
                      <div style={{ marginBottom: 16 }}>
                        <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 8 }}>AI-GENERATED SOLUTION (confidence: {Math.round((latestSol.confidence_score || 0) * 100)}%)</div>
                        {latestSol.can_fix === false ? (
                          <div style={{ color: 'var(--amb)', fontSize: 13 }}>⚠ {latestSol.cannot_fix_reason || 'Cannot generate reliable fix — human review required.'}</div>
                        ) : (
                          <>
                            <div style={{ fontSize: 13, marginBottom: 10 }}>{latestSol.rationale}</div>
                            {latestSol.original_snippet && (
                              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 10 }}>
                                <div>
                                  <div style={{ fontSize: 10, color: 'var(--red)', marginBottom: 4 }}>BEFORE</div>
                                  <pre className="mono" style={{ background: 'rgba(255,40,40,0.06)', border: '1px solid rgba(255,40,40,0.15)', borderRadius: 6, padding: '8px 10px', fontSize: 11, overflowX: 'auto', margin: 0, maxHeight: 160, overflowY: 'auto' }}>
                                    {latestSol.original_snippet}
                                  </pre>
                                </div>
                                <div>
                                  <div style={{ fontSize: 10, color: '#00cc77', marginBottom: 4 }}>AFTER</div>
                                  <pre className="mono" style={{ background: 'rgba(0,200,100,0.06)', border: '1px solid rgba(0,200,100,0.15)', borderRadius: 6, padding: '8px 10px', fontSize: 11, overflowX: 'auto', margin: 0, maxHeight: 160, overflowY: 'auto' }}>
                                    {latestSol.patched_snippet}
                                  </pre>
                                </div>
                              </div>
                            )}
                          </>
                        )}
                      </div>
                    ) : (
                      <div style={{ marginBottom: 16 }}>
                        <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>SUGGESTED FIX DIRECTION</div>
                        <div style={{ fontSize: 13 }}>{issue.suggested_fix}</div>
                      </div>
                    )}

                    {/* Action buttons */}
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      {!latestSol && (
                        <button className="btn" onClick={() => generateSolution(issue.issue_id)} disabled={generatingSolution === issue.issue_id}>
                          {generatingSolution === issue.issue_id
                            ? <><Loader2 size={12} /> Generating…</>
                            : <><Wrench size={12} /> Generate AI Fix</>}
                        </button>
                      )}
                      {latestSol && issue.approval_status === 'pending' && (
                        <>
                          <button className="btn" onClick={() => approveIssue(issue.issue_id)} style={{ color: '#00cc77', borderColor: '#00cc77' }}>
                            <ThumbsUp size={12} /> Approve Fix
                          </button>
                          <button className="btn" onClick={() => rejectIssue(issue.issue_id)} style={{ color: 'var(--red)', borderColor: 'var(--red)' }}>
                            <ThumbsDown size={12} /> Reject
                          </button>
                        </>
                      )}
                      {(latestSol || issue.approval_status === 'rejected') && (
                        <button className="btn" onClick={() => requestAlternative(issue.issue_id)} disabled={generatingSolution === issue.issue_id} style={{ color: 'var(--mut)' }}>
                          <RefreshCw size={12} /> Alternative
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )
          })}

          {/* Apply button */}
          {approvedCount > 0 && (
            <div style={{ marginTop: 16, display: 'flex', gap: 10 }}>
              <button className="btn" onClick={applyPatches} disabled={isPatching} style={{ background: 'rgba(0,240,255,0.15)', color: 'var(--cy)', borderColor: 'var(--cy)' }}>
                {isPatching ? <><Loader2 size={14} /> Applying…</> : <><ClipboardCheck size={14} /> Apply {approvedCount} Approved {approvedCount === 1 ? 'Patch' : 'Patches'}</>}
              </button>
            </div>
          )}
        </div>
      )}

      {/* ── STEP: Patching ── */}
      {step === 'patching' && (
        <div className="glass" style={{ padding: 32, textAlign: 'center' }}>
          <Wrench size={36} style={{ color: 'var(--cy)', marginBottom: 16 }} />
          <div style={{ fontWeight: 600, marginBottom: 8 }}>Applying Approved Patches…</div>
          <div style={{ color: 'var(--mut)', fontSize: 13 }}>Modifying working copy only. Original ZIP preserved.</div>
        </div>
      )}

      {/* ── STEP: Validation ── */}
      {step === 'validation' && validation && (
        <div>
          <div className="glass" style={{ padding: 20, marginBottom: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
              <ShieldCheck size={20} style={{ color: validation.gatekeeper_decision === 'APPROVED' ? '#00cc77' : 'var(--amb)' }} />
              <div style={{ fontWeight: 700, fontSize: 15 }}>
                Gatekeeper: <span style={{ color: validation.gatekeeper_decision === 'APPROVED' ? '#00cc77' : validation.gatekeeper_decision === 'REJECTED' ? 'var(--red)' : 'var(--amb)' }}>
                  {validation.gatekeeper_decision}
                </span>
              </div>
            </div>
            <div style={{ fontSize: 13, color: 'var(--mut)', marginBottom: 12 }}>{validation.gatekeeper_reason}</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10 }}>
              <div style={{ textAlign: 'center', padding: 12, background: 'rgba(255,255,255,0.03)', borderRadius: 8 }}>
                <div style={{ fontSize: 11, color: 'var(--mut)' }}>Syntax</div>
                <div style={{ fontWeight: 600, color: validation.syntax_check === 'passed' ? '#00cc77' : 'var(--red)' }}>{validation.syntax_check}</div>
              </div>
              <div style={{ textAlign: 'center', padding: 12, background: 'rgba(255,255,255,0.03)', borderRadius: 8 }}>
                <div style={{ fontSize: 11, color: 'var(--mut)' }}>Files Modified</div>
                <div style={{ fontWeight: 600, color: 'var(--cy)' }}>{validation.modified_files?.length || 0}</div>
              </div>
              <div style={{ textAlign: 'center', padding: 12, background: 'rgba(255,255,255,0.03)', borderRadius: 8 }}>
                <div style={{ fontSize: 11, color: 'var(--mut)' }}>Patches Applied</div>
                <div style={{ fontWeight: 600, color: '#00cc77' }}>{patchResult?.applied || 0}</div>
              </div>
            </div>
            {validation.modified_files?.length > 0 && (
              <div style={{ marginTop: 12 }}>
                <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>MODIFIED FILES</div>
                {validation.modified_files.map((f: string) => (
                  <div key={f} className="mono" style={{ fontSize: 12, color: '#00cc77', padding: '2px 0' }}>✓ {f}</div>
                ))}
              </div>
            )}
            {validation.test_check === 'failed' && validation.test_output && (
              <div style={{ marginTop: 12 }}>
                <div style={{ fontSize: 11, color: 'var(--red)', marginBottom: 4 }}>FAILING TEST DETAILS</div>
                <pre className="mono" style={{ background: 'rgba(255,40,40,0.08)', border: '1px solid rgba(255,40,40,0.25)', borderRadius: 6, padding: '8px 10px', fontSize: 11, maxHeight: 180, overflow: 'auto', margin: 0 }}>
                  {validation.test_output}
                </pre>
              </div>
            )}
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button
              className="btn"
              onClick={exportZip}
              disabled={isExporting || validation.gatekeeper_decision !== 'APPROVED'}
              style={{
                background: validation.gatekeeper_decision === 'APPROVED' ? 'rgba(0,200,100,0.15)' : 'rgba(255,255,255,0.04)',
                color: validation.gatekeeper_decision === 'APPROVED' ? '#00cc77' : 'var(--mut)',
                borderColor: validation.gatekeeper_decision === 'APPROVED' ? '#00cc77' : 'rgba(255,255,255,0.12)',
                cursor: validation.gatekeeper_decision === 'APPROVED' ? 'pointer' : 'not-allowed'
              }}
            >
              {isExporting ? <><Loader2 size={14} /> Packaging…</> : <><PackageCheck size={14} /> Generate Repaired ZIP</>}
            </button>
            <button className="btn" onClick={() => setStep('review')} style={{ color: 'var(--mut)' }}>← Back to Review</button>
          </div>
        </div>
      )}

      {/* ── STEP: Export ── */}
      {step === 'export' && exportMeta && (
        <div>
          <div className="glass" style={{ padding: 24, background: 'rgba(0,200,100,0.07)', borderColor: '#00cc77', marginBottom: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16 }}>
              <CheckCircle2 size={24} color="#00cc77" />
              <div>
                <div style={{ fontWeight: 700, fontSize: 15, color: '#00cc77' }}>Repair Complete</div>
                <div style={{ fontSize: 12, color: 'var(--mut)' }}>Repaired ZIP is ready for download</div>
              </div>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '8px 24px', fontSize: 13 }}>
              <div><span style={{ color: 'var(--mut)' }}>Original: </span><span className="mono">{exportMeta.original_filename}</span></div>
              <div><span style={{ color: 'var(--mut)' }}>Repaired: </span><span className="mono" style={{ color: 'var(--cy)' }}>{exportMeta.repaired_filename}</span></div>
              <div><span style={{ color: 'var(--mut)' }}>Size: </span>{formatBytes(exportMeta.export_size_bytes)}</div>
              <div><span style={{ color: 'var(--mut)' }}>Files: </span>{exportMeta.files_packaged}</div>
              <div><span style={{ color: 'var(--mut)' }}>Issues repaired: </span><span style={{ color: '#00cc77' }}>{exportMeta.repaired_issues}</span></div>
              <div><span style={{ color: 'var(--mut)' }}>Gatekeeper: </span><span style={{ color: '#00cc77' }}>{exportMeta.gatekeeper_decision}</span></div>
            </div>
            {exportMeta.modified_files?.length > 0 && (
              <div style={{ marginTop: 12 }}>
                <div style={{ fontSize: 11, color: 'var(--mut)', marginBottom: 4 }}>MODIFIED FILES INCLUDED</div>
                {exportMeta.modified_files.map((f: string) => (
                  <div key={f} className="mono" style={{ fontSize: 12, color: '#00cc77' }}>✓ {f}</div>
                ))}
              </div>
            )}
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn" onClick={downloadZip} style={{ background: 'rgba(0,200,100,0.15)', color: '#00cc77', borderColor: '#00cc77', fontSize: 14, padding: '10px 20px' }}>
              <Download size={16} /> Download Repaired ZIP
            </button>
            <button className="btn" onClick={reset} style={{ color: 'var(--mut)' }}>Analyze Another Project</button>
          </div>
        </div>
      )}
    </div>
  )
}

export default ProjectUploadView
