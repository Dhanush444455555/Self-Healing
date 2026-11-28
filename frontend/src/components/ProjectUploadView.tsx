import React, { useState, useRef, useCallback } from 'react'
import {
  UploadCloud, FileArchive, CheckCircle2, AlertTriangle, X,
  Play, FolderTree, Cpu, ShieldCheck, FileCode, Layers, RefreshCw
} from 'lucide-react'
import { api } from '../services/api'
import type { Scenario, ProjectUploadResponse, ProjectInfo } from '../types'

interface Props {
  onAnalyzeStarted: (runId: string, projectId: string) => void
  onSwitchToMonitor: () => void
}

function formatBytes(bytes: number, decimals = 2) {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const dm = decimals < 0 ? 0 : decimals
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i]
}

export function ProjectUploadView({ onAnalyzeStarted, onSwitchToMonitor }: Props) {
  const [dragActive, setDragActive] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [uploadResult, setUploadResult] = useState<ProjectUploadResponse | null>(null)
  const [projectInfo, setProjectInfo] = useState<ProjectInfo | null>(null)
  const [scenario, setScenario] = useState<Scenario>('recoverable_failure')
  const [activeTab, setActiveTab] = useState<'files' | 'tools' | 'tests'>('files')

  const inputRef = useRef<HTMLInputElement>(null)

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true)
    } else if (e.type === 'dragleave') {
      setDragActive(false)
    }
  }, [])

  const selectFile = (selectedFile: File) => {
    setError(null)
    setUploadResult(null)
    setProjectInfo(null)
    setUploadProgress(null)

    if (!selectedFile.name.toLowerCase().endsWith('.zip')) {
      setError(`Invalid file '${selectedFile.name}'. Aegis only accepts .zip archives.`)
      return
    }

    // 50 MB client-side safeguard
    if (selectedFile.size > 50 * 1024 * 1024) {
      setError('File exceeds maximum upload limit of 50 MB.')
      return
    }

    setFile(selectedFile)
  }

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      selectFile(e.dataTransfer.files[0])
    }
  }, [])

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      selectFile(e.target.files[0])
    }
  }

  const removeFile = () => {
    setFile(null)
    setUploadProgress(null)
    setUploadResult(null)
    setProjectInfo(null)
    setError(null)
    if (inputRef.current) inputRef.current.value = ''
  }

  const loadReferenceSample = async () => {
    setError(null)
    setIsUploading(true)
    setUploadProgress(50)
    try {
      let details: ProjectInfo
      try {
        details = await api.getProject('proj_reference_codefix')
      } catch {
        details = {
          project_id: 'proj_reference_codefix',
          total_files: 21,
          python_files: ['agent_graph.py', 'codefix_mcp_server.py', 'language_detector.py', 'llm_patch_generator.py', 'web_app.py'],
          entrypoints: ['Web-Multi-Language-CodeFix-Agent-main/agent_graph.py'],
          tests: ['skills/python_test_fix_skill.py'],
          file_tree: [
            'Web-Multi-Language-CodeFix-Agent-main/agent_graph.py',
            'Web-Multi-Language-CodeFix-Agent-main/codefix_mcp_server.py',
            'Web-Multi-Language-CodeFix-Agent-main/language_detector.py',
            'Web-Multi-Language-CodeFix-Agent-main/llm_patch_generator.py',
            'Web-Multi-Language-CodeFix-Agent-main/memory_manager.py',
            'Web-Multi-Language-CodeFix-Agent-main/web_app.py',
            'Web-Multi-Language-CodeFix-Agent-main/requirements.txt'
          ],
          tools_discovered: [
            { name: 'execute_tool', file: 'agent_graph.py', parameters: ['name', 'payload'], dangerous_write: false },
            { name: 'generate_patch', file: 'llm_patch_generator.py', parameters: ['code', 'error'], dangerous_write: true }
          ],
          prompts_discovered: [
            { name: 'codefix_prompt', content: 'You are an autonomous code repair agent. Fix bugs and verify.', file: 'agent_graph.py' }
          ],
          has_tests: true,
          extracted_path: 'data/projects/proj_reference_codefix/extracted'
        }
      }

      setUploadProgress(100)
      setFile(new File([''], 'Web-Multi-Language-CodeFix-Agent-main.zip', { type: 'application/zip' }))
      setUploadResult({
        project_id: 'proj_reference_codefix',
        filename: 'Web-Multi-Language-CodeFix-Agent-main.zip',
        file_size_bytes: 45960,
        extracted_files_count: details.total_files || 21,
        extracted_size_bytes: 142800,
        extraction_status: 'success',
        detected_entrypoints: details.entrypoints,
        detected_tests: details.tests,
        file_tree: details.file_tree,
        created_at: new Date().toISOString()
      })
      setProjectInfo(details)
    } catch (err: any) {
      setError(err?.message || 'Failed to load reference project')
    } finally {
      setIsUploading(false)
    }
  }

  const handleUpload = async () => {
    if (!file) return
    setIsUploading(true)
    setError(null)
    setUploadProgress(0)

    try {
      const res = await api.uploadProject(file, (pct) => {
        setUploadProgress(pct)
      })
      setUploadResult(res)
      setUploadProgress(100)

      // Fetch deeper topology
      try {
        const details = await api.getProject(res.project_id)
        setProjectInfo(details)
      } catch {
        // Topology fallback to upload response
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to upload project ZIP')
      setUploadProgress(null)
    } finally {
      setIsUploading(false)
    }
  }

  const handleStartAnalysis = async () => {
    if (!uploadResult) return
    setIsAnalyzing(true)
    setError(null)

    try {
      const res = await api.analyzeProject(uploadResult.project_id, scenario)
      onAnalyzeStarted(res.run_id, uploadResult.project_id)
      onSwitchToMonitor()
    } catch (err: any) {
      setError(err?.message || 'Failed to start project analysis workflow')
      setIsAnalyzing(false)
    }
  }

  return (
    <div style={{ maxWidth: 960, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div>
        <h2 style={{ fontSize: 24, fontWeight: 700, margin: '0 0 6px', letterSpacing: '-0.02em', display: 'flex', alignItems: 'center', gap: 10 }}>
          <FileArchive size={26} style={{ color: 'var(--cy)' }} />
          Project ZIP Ingestion & Autonomous Analysis
        </h2>
        <p style={{ margin: 0, color: 'var(--mut)', fontSize: 14 }}>
          Upload your AI agent or software repository as a <code style={{ color: 'var(--cy)', background: 'rgba(0,240,255,0.08)', padding: '2px 6px', borderRadius: 4 }}>.zip</code> archive.
          Aegis validates integrity, isolates untrusted code in a micro-sandbox, extracts topology, runs adversarial red-team verification, and synthesizes healing patches via NVIDIA Nemotron.
        </p>
      </div>

      {/* Upload Zone */}
      <div
        className={`glass ${dragActive ? 'drag-active' : ''}`}
        onDragEnter={handleDrag}
        onDragOver={handleDrag}
        onDragLeave={handleDrag}
        onDrop={handleDrop}
        style={{
          padding: '36px 24px',
          borderRadius: 14,
          border: `2px dashed ${dragActive ? 'var(--cy)' : 'rgba(255,255,255,0.15)'}`,
          background: dragActive ? 'rgba(0, 240, 255, 0.05)' : 'rgba(10, 16, 30, 0.65)',
          transition: 'all 0.2s ease',
          textAlign: 'center',
          position: 'relative'
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".zip,application/zip"
          onChange={handleFileInputChange}
          style={{ display: 'none' }}
          id="zip-upload-input"
        />

        {!file ? (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 }}>
            <div
              style={{
                width: 64,
                height: 64,
                borderRadius: '50%',
                background: 'rgba(0, 240, 255, 0.1)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--cy)',
                border: '1px solid rgba(0, 240, 255, 0.3)'
              }}
            >
              <UploadCloud size={32} />
            </div>

            <div>
              <div style={{ fontSize: 16, fontWeight: 600, color: '#f3f4f6', marginBottom: 4 }}>
                Drag and drop your project ZIP file here
              </div>
              <div style={{ fontSize: 13, color: 'var(--mut)' }}>
                Supports Python agent frameworks, tool services, and API workflows (Max: 50 MB)
              </div>
            </div>

            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', justifyContent: 'center' }}>
              <button
                type="button"
                className="btn"
                onClick={() => inputRef.current?.click()}
                style={{ display: 'inline-flex', alignItems: 'center', gap: 8, padding: '10px 22px', fontSize: 14 }}
              >
                <FileArchive size={16} /> Browse Files
              </button>
              <button
                type="button"
                className="btn"
                onClick={loadReferenceSample}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 8,
                  padding: '10px 20px',
                  fontSize: 14,
                  borderColor: 'var(--cy)',
                  color: 'var(--cy)'
                }}
              >
                <FileCode size={16} /> Load Reference ZIP (Web-Multi-Language-CodeFix-Agent-main.zip)
              </button>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, textAlign: 'left' }}>
            {/* Selected File Card */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '14px 18px',
                background: 'rgba(255, 255, 255, 0.04)',
                borderRadius: 10,
                border: '1px solid rgba(255, 255, 255, 0.08)'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                <div
                  style={{
                    width: 44,
                    height: 44,
                    borderRadius: 8,
                    background: uploadResult ? 'rgba(16, 185, 129, 0.15)' : 'rgba(0, 240, 255, 0.12)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: uploadResult ? 'var(--grn)' : 'var(--cy)'
                  }}
                >
                  <FileArchive size={24} />
                </div>
                <div>
                  <div style={{ fontSize: 15, fontWeight: 600, color: '#fff' }}>{file.name}</div>
                  <div style={{ fontSize: 12, color: 'var(--mut)' }}>
                    {formatBytes(file.size)} • ZIP Archive
                    {uploadResult && <span style={{ color: 'var(--grn)', marginLeft: 8 }}>• Uploaded & Verified</span>}
                  </div>
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                {!uploadResult && !isUploading && (
                  <button
                    type="button"
                    className="btn sm"
                    onClick={handleUpload}
                    style={{ background: 'var(--cy)', color: '#000', fontWeight: 600 }}
                  >
                    Upload & Extract
                  </button>
                )}
                <button
                  type="button"
                  className="btn sm red"
                  onClick={removeFile}
                  disabled={isUploading || isAnalyzing}
                  title="Remove File"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}
                >
                  <X size={14} /> Remove
                </button>
              </div>
            </div>

            {/* Upload Progress Bar */}
            {uploadProgress !== null && (
              <div style={{ width: '100%' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: 'var(--mut)', marginBottom: 6 }}>
                  <span>{uploadProgress === 100 ? 'Validating integrity and extracting...' : 'Uploading archive...'}</span>
                  <span className="mono" style={{ color: 'var(--cy)' }}>{uploadProgress}%</span>
                </div>
                <div style={{ width: '100%', height: 6, background: 'rgba(255,255,255,0.1)', borderRadius: 3, overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${uploadProgress}%`,
                      height: '100%',
                      background: 'linear-gradient(90deg, #00f0ff, #10b981)',
                      transition: 'width 0.25s ease'
                    }}
                  />
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Error Message */}
      {error && (
        <div
          className="glass"
          style={{
            borderColor: 'var(--red)',
            background: 'rgba(239, 68, 68, 0.08)',
            color: '#fca5a5',
            padding: '14px 18px',
            borderRadius: 10,
            display: 'flex',
            alignItems: 'center',
            gap: 12
          }}
        >
          <AlertTriangle size={20} style={{ color: 'var(--red)', flexShrink: 0 }} />
          <span style={{ fontSize: 14 }}>{error}</span>
        </div>
      )}

      {/* Successful Upload & Extracted Project Topology */}
      {uploadResult && (
        <div className="glass" style={{ borderRadius: 14, padding: 22, display: 'flex', flexDirection: 'column', gap: 18 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <CheckCircle2 size={22} style={{ color: 'var(--grn)' }} />
              <div>
                <h3 style={{ margin: 0, fontSize: 16, fontWeight: 600 }}>Project Extracted Successfully</h3>
                <span className="mono" style={{ fontSize: 12, color: 'var(--mut)' }}>ID: {uploadResult.project_id}</span>
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <select
                className="sel"
                value={scenario}
                onChange={(e) => setScenario(e.target.value as Scenario)}
                aria-label="Workflow scenario"
                style={{ padding: '8px 12px', fontSize: 13 }}
              >
                <option value="recoverable_failure">Recoverable Failure (Prompt Injection / Schema Drift)</option>
                <option value="success">Nominal Validation (All Tests Pass)</option>
                <option value="failed">Unrecoverable Breach (Max Retries Exceeded)</option>
              </select>

              <button
                type="button"
                className="btn red"
                onClick={handleStartAnalysis}
                disabled={isAnalyzing}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 8,
                  padding: '10px 22px',
                  fontSize: 14,
                  fontWeight: 600,
                  boxShadow: '0 0 16px rgba(255, 45, 61, 0.35)'
                }}
              >
                {isAnalyzing ? <RefreshCw size={16} className="spin" /> : <Play size={16} />}
                Start Analysis
              </button>
            </div>
          </div>

          {/* Quick Metrics Bar */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
            <div className="glass" style={{ padding: '12px 16px', borderRadius: 8 }}>
              <div style={{ fontSize: 12, color: 'var(--mut)', marginBottom: 4 }}>Files Extracted</div>
              <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--cy)' }}>{uploadResult.extracted_files_count}</div>
            </div>
            <div className="glass" style={{ padding: '12px 16px', borderRadius: 8 }}>
              <div style={{ fontSize: 12, color: 'var(--mut)', marginBottom: 4 }}>Total Extracted Size</div>
              <div style={{ fontSize: 18, fontWeight: 700, color: '#fff' }}>{formatBytes(uploadResult.extracted_size_bytes)}</div>
            </div>
            <div className="glass" style={{ padding: '12px 16px', borderRadius: 8 }}>
              <div style={{ fontSize: 12, color: 'var(--mut)', marginBottom: 4 }}>Detected Entrypoint</div>
              <div className="mono" style={{ fontSize: 13, color: 'var(--grn)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {uploadResult.detected_entrypoints[0] || 'Auto-detected'}
              </div>
            </div>
            <div className="glass" style={{ padding: '12px 16px', borderRadius: 8 }}>
              <div style={{ fontSize: 12, color: 'var(--mut)', marginBottom: 4 }}>Test Suites</div>
              <div style={{ fontSize: 16, fontWeight: 600, color: uploadResult.detected_tests.length ? 'var(--grn)' : 'var(--amb)' }}>
                {uploadResult.detected_tests.length ? `${uploadResult.detected_tests.length} test suite(s)` : 'None detected'}
              </div>
            </div>
          </div>

          {/* Topology Tabs */}
          <div style={{ display: 'flex', gap: 8, borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: 8 }}>
            <button
              type="button"
              className={`btn sm ${activeTab === 'files' ? 'red' : ''}`}
              onClick={() => setActiveTab('files')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
            >
              <FolderTree size={14} /> File Tree ({uploadResult.file_tree.length})
            </button>
            <button
              type="button"
              className={`btn sm ${activeTab === 'tools' ? 'red' : ''}`}
              onClick={() => setActiveTab('tools')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
            >
              <Cpu size={14} /> Discovered Tools ({projectInfo?.tools_discovered?.length || 0})
            </button>
            <button
              type="button"
              className={`btn sm ${activeTab === 'tests' ? 'red' : ''}`}
              onClick={() => setActiveTab('tests')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
            >
              <ShieldCheck size={14} /> Test Files ({uploadResult.detected_tests.length})
            </button>
          </div>

          {/* Tab Contents */}
          {activeTab === 'files' && (
            <div
              className="mono"
              style={{
                maxHeight: 180,
                overflowY: 'auto',
                padding: '10px 14px',
                background: '#040711',
                borderRadius: 8,
                fontSize: 12,
                color: '#cbd5e1',
                border: '1px solid rgba(255,255,255,0.06)'
              }}
            >
              {uploadResult.file_tree.map((p, i) => (
                <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '3px 0' }}>
                  <FileCode size={13} style={{ color: p.endsWith('.py') ? 'var(--cy)' : 'var(--mut)' }} />
                  <span>{p}</span>
                </div>
              ))}
            </div>
          )}

          {activeTab === 'tools' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 180, overflowY: 'auto' }}>
              {projectInfo?.tools_discovered && projectInfo.tools_discovered.length > 0 ? (
                projectInfo.tools_discovered.map((tool, i) => (
                  <div
                    key={i}
                    className="glass"
                    style={{
                      padding: '8px 12px',
                      borderRadius: 6,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      fontSize: 13
                    }}
                  >
                    <div>
                      <b className="mono" style={{ color: 'var(--cy)' }}>{tool.name}()</b>
                      <span style={{ color: 'var(--mut)', marginLeft: 8, fontSize: 11 }}>in {tool.file}</span>
                    </div>
                    {tool.dangerous_write && (
                      <span className="pill" style={{ borderColor: 'var(--amb)', color: 'var(--amb)', fontSize: 10, padding: '2px 8px' }}>
                        State Mutation
                      </span>
                    )}
                  </div>
                ))
              ) : (
                <div style={{ padding: 16, color: 'var(--mut)', textAlign: 'center', fontSize: 13 }}>
                  No standalone tool functions detected. Standard entrypoint execution will be used.
                </div>
              )}
            </div>
          )}

          {activeTab === 'tests' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 180, overflowY: 'auto' }}>
              {uploadResult.detected_tests.length > 0 ? (
                uploadResult.detected_tests.map((testFile, i) => (
                  <div
                    key={i}
                    className="glass mono"
                    style={{ padding: '8px 12px', borderRadius: 6, color: 'var(--grn)', fontSize: 12 }}
                  >
                    ✓ {testFile}
                  </div>
                ))
              ) : (
                <div style={{ padding: 16, color: 'var(--mut)', textAlign: 'center', fontSize: 13 }}>
                  No existing test suites found. Aegis RedTeam agent will synthesize adversarial suites dynamically.
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
