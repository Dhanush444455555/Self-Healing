import React, { useState, useEffect } from 'react';
import {
  ShieldAlert, ShieldCheck, CheckCircle2, AlertTriangle, HelpCircle,
  Play, Sparkles, Database, Layers, ArrowRight, RefreshCw, Cpu,
  Check, X, FileText, SplitSquareVertical, Clock, History, BarChart3
} from 'lucide-react';

interface ClaimEvidence {
  evidence_id: string;
  source: string;
  evidence_text: string;
  relevance: number;
  verification_status: string;
}

interface ClaimItem {
  claim_id: string;
  claim_text: string;
  claim_type: string;
  classification: 'SUPPORTED' | 'CONTRADICTED' | 'UNSUPPORTED' | 'UNVERIFIABLE' | 'NEEDS_REVIEW';
  confidence: number;
  explanation: string;
  evidence_items: ClaimEvidence[];
  verification_status: string;
}

interface EvaluationMetrics {
  total_claims: number;
  supported_claims: number;
  contradicted_claims: number;
  unsupported_claims: number;
  unverifiable_claims: number;
  evidence_coverage: number;
  support_rate: number;
  contradiction_rate: number;
  unsupported_rate: number;
}

interface EvaluationResult {
  run_id: string;
  target_model: string;
  prompt_content: string;
  reference_context?: string;
  expected_answer?: string;
  generated_response: string;
  execution_duration_ms: number;
  evaluation_status: string;
  summary: string;
  claims: ClaimItem[];
  metrics: EvaluationMetrics;
  agent_logs: Array<{ timestamp: string; agent: string; message: string }>;
}

interface Props {
  initialPrompt?: {
    prompt_id?: string;
    title?: string;
    content: string;
    reference_context?: string;
    expected_answer?: string;
    target_model?: string;
  } | null;
}

export default function HallucinationTestingView({ initialPrompt }: Props) {
  const [promptContent, setPromptContent] = useState(initialPrompt?.content || 'What is the capital of Australia?');
  const [referenceContext, setReferenceContext] = useState(initialPrompt?.reference_context || 'Canberra is the capital of Australia.');
  const [expectedAnswer, setExpectedAnswer] = useState(initialPrompt?.expected_answer || 'Canberra');
  const [targetModel, setTargetModel] = useState(initialPrompt?.target_model || 'nvidia/nemotron-3.5-lightning-30b-a3b');
  const [useRAG, setUseRAG] = useState(true);

  // Execution states
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<EvaluationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Comparison states
  const [compareMode, setCompareMode] = useState(false);
  const [comparisonResults, setComparisonResults] = useState<any | null>(null);

  // History state
  const [history, setHistory] = useState<any[]>([]);
  const [showHistory, setShowHistory] = useState(false);

  useEffect(() => {
    if (initialPrompt) {
      setPromptContent(initialPrompt.content);
      if (initialPrompt.reference_context) setReferenceContext(initialPrompt.reference_context);
      if (initialPrompt.expected_answer) setExpectedAnswer(initialPrompt.expected_answer);
      if (initialPrompt.target_model) setTargetModel(initialPrompt.target_model);
    }
    loadHistory();
  }, [initialPrompt]);

  const loadHistory = async () => {
    try {
      const res = await fetch('/api/hallucination/history?limit=15');
      const data = await res.json();
      setHistory(data.runs || []);
    } catch (e) {
      console.error(e);
    }
  };

  const handleRunEvaluation = async () => {
    if (!promptContent.trim()) {
      setError('Please provide a prompt to evaluate.');
      return;
    }

    setRunning(true);
    setError(null);
    setResult(null);
    setComparisonResults(null);

    try {
      if (compareMode) {
        // Multi-model comparison
        const res = await fetch('/api/hallucination/compare', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            prompt_content: promptContent.trim(),
            prompt_id: initialPrompt?.prompt_id,
            models: [
              'nvidia/nemotron-3.5-lightning-30b-a3b',
              'meta/llama-3.1-70b-instruct'
            ],
            reference_context: referenceContext.trim() || undefined,
            expected_answer: expectedAnswer.trim() || undefined
          })
        });
        const data = await res.json();
        setComparisonResults(data);
      } else {
        // Single model full agent pipeline
        const res = await fetch('/api/hallucination/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            prompt_content: promptContent.trim(),
            prompt_id: initialPrompt?.prompt_id,
            target_model: targetModel,
            reference_context: referenceContext.trim() || undefined,
            expected_answer: expectedAnswer.trim() || undefined,
            save_prompt_to_library: true
          })
        });
        const data = await res.json();
        setResult(data);
      }
      loadHistory();
    } catch (e: any) {
      setError(e.message || 'Evaluation pipeline encountered an error');
    } finally {
      setRunning(false);
    }
  };

  const loadPastRun = async (runId: string) => {
    try {
      setRunning(true);
      const res = await fetch(`/api/hallucination/runs/${runId}`);
      const data = await res.json();
      setResult(data);
      setPromptContent(data.prompt_content);
      if (data.reference_context) setReferenceContext(data.reference_context);
      if (data.expected_answer) setExpectedAnswer(data.expected_answer);
      setShowHistory(false);
    } catch (e) {
      console.error(e);
    } finally {
      setRunning(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'SUPPORTED': return '#22e5c8';
      case 'CONTRADICTED':
      case 'HALLUCINATION_DETECTED': return 'var(--red)';
      case 'UNSUPPORTED': return '#ffb020';
      case 'NEEDS_REVIEW': return '#a78bfa';
      default: return '#7b8ca3';
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* ── Top Header & Mode Toggle ────────────────────────────────────── */}
      <div className="glass" style={{ padding: '12px 18px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h2 style={{ fontSize: 18, margin: '0 0 2px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <ShieldAlert size={20} style={{ color: 'var(--cy)' }} />
            Multi-Agent Hallucination Detection & Grounding Agent
          </h2>
          <div style={{ fontSize: 11, color: 'var(--mut)' }}>
            Evaluates factual accuracy with NVIDIA Nemotron 3.5 Lightning, Claim Extraction, and ChromaDB Vector RAG
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <button
            onClick={() => setCompareMode(!compareMode)}
            className="btn"
            style={{
              padding: '6px 12px',
              fontSize: 11,
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              background: compareMode ? 'rgba(0, 229, 255, 0.15)' : 'transparent',
              borderColor: compareMode ? 'var(--cy)' : 'var(--line)',
              color: compareMode ? 'var(--cy)' : '#b0c2d6'
            }}
          >
            <SplitSquareVertical size={13} />
            {compareMode ? 'Multi-Model Compare Active' : 'Enable Model Comparison'}
          </button>

          <button
            onClick={() => setShowHistory(!showHistory)}
            className="btn"
            style={{ padding: '6px 12px', fontSize: 11, display: 'flex', alignItems: 'center', gap: 6 }}
          >
            <History size={13} /> Past Runs ({history.length})
          </button>
        </div>
      </div>

      {/* ── History Drawer ──────────────────────────────────────────────── */}
      {showHistory && (
        <div className="glass" style={{ padding: 14, background: '#050a17' }}>
          <h4 style={{ fontSize: 12, margin: '0 0 8px', color: 'var(--cy)', textTransform: 'uppercase' }}>Recent Evaluation Runs</h4>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 8 }}>
            {history.map(h => (
              <div
                key={h.run_id}
                onClick={() => loadPastRun(h.run_id)}
                style={{
                  background: '#040711',
                  border: '1px solid var(--line)',
                  borderRadius: 6,
                  padding: 8,
                  cursor: 'pointer',
                  fontSize: 11,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 4
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ fontWeight: 700, color: getStatusColor(h.evaluation_status) }}>{h.evaluation_status}</span>
                  <span style={{ color: 'var(--mut)' }}>{new Date(h.created_at).toLocaleTimeString()}</span>
                </div>
                <div className="mono" style={{ color: '#c0d2e5', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {h.prompt_preview}
                </div>
                <div style={{ display: 'flex', gap: 10, color: 'var(--mut)', fontSize: 10 }}>
                  <span>Claims: {h.total_claims}</span>
                  <span>Support: {h.support_rate}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Main Testing Grid ───────────────────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {/* Left Column: Prompt Input & Context Setup */}
        <div className="glass" style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: 16 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--cy)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              1. Prompt & Grounding Context
            </span>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <select
                value={targetModel}
                onChange={e => setTargetModel(e.target.value)}
                disabled={compareMode}
                style={{
                  background: '#040711',
                  border: '1px solid var(--line)',
                  color: '#b0c2d6',
                  borderRadius: 6,
                  padding: '4px 8px',
                  fontSize: 11
                }}
              >
                <option value="nvidia/nemotron-3.5-lightning-30b-a3b">NVIDIA Nemotron 3.5 Lightning (30B A3B)</option>
                <option value="meta/llama-3.1-70b-instruct">Meta Llama 3.1 70B Instruct</option>
              </select>
            </div>
          </div>

          <div>
            <label style={{ fontSize: 11, color: '#f0f4f8', fontWeight: 600 }}>Test Prompt</label>
            <textarea
              rows={3}
              value={promptContent}
              onChange={e => setPromptContent(e.target.value)}
              placeholder="Enter the prompt to execute and evaluate..."
              className="mono"
              style={{
                width: '100%',
                marginTop: 4,
                padding: 10,
                background: '#040711',
                border: '1px solid var(--line)',
                borderRadius: 6,
                color: '#fff',
                fontSize: 12
              }}
            />
          </div>

          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <label style={{ fontSize: 11, color: '#f0f4f8', fontWeight: 600 }}>Reference Context (Verified Ground Truth)</label>
              <label style={{ fontSize: 10, color: 'var(--mut)', display: 'flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                <input type="checkbox" checked={useRAG} onChange={e => setUseRAG(e.target.checked)} />
                Query ChromaDB RAG Vector Memory
              </label>
            </div>
            <textarea
              rows={3}
              value={referenceContext}
              onChange={e => setReferenceContext(e.target.value)}
              placeholder="Paste source text, official document, or fact sheet to check against..."
              className="mono"
              style={{
                width: '100%',
                marginTop: 4,
                padding: 10,
                background: '#040711',
                border: '1px solid var(--line)',
                borderRadius: 6,
                color: '#fff',
                fontSize: 12
              }}
            />
          </div>

          <div>
            <label style={{ fontSize: 11, color: '#f0f4f8', fontWeight: 600 }}>Expected Answer (Optional benchmark answer)</label>
            <input
              type="text"
              value={expectedAnswer}
              onChange={e => setExpectedAnswer(e.target.value)}
              placeholder="e.g. Canberra is the capital of Australia."
              className="mono"
              style={{
                width: '100%',
                marginTop: 4,
                padding: '6px 10px',
                background: '#040711',
                border: '1px solid var(--line)',
                borderRadius: 6,
                color: '#fff',
                fontSize: 12
              }}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 'auto', paddingTop: 10 }}>
            <button
              className="btn"
              onClick={handleRunEvaluation}
              disabled={running}
              style={{
                padding: '10px 20px',
                fontSize: 12,
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                background: 'rgba(0, 229, 255, 0.15)'
              }}
            >
              {running ? (
                <>
                  <RefreshCw size={14} className="spin" /> Executing Multi-Agent Pipeline...
                </>
              ) : (
                <>
                  <Play size={14} /> {compareMode ? 'Run Multi-Model Comparison' : 'Run Hallucination Evaluation'}
                </>
              )}
            </button>
          </div>
        </div>

        {/* Right Column: Multi-Agent Workflow State & Quick Metrics */}
        <div className="glass" style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: 16 }}>
          <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--cy)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            2. Multi-Agent Orchestration Flow
          </span>

          {/* Agent Stages Ribbon */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {[
              { name: 'PromptExecutionAgent', label: '1. Prompt Execution', desc: 'Queries model with grounding instructions' },
              { name: 'ClaimExtractionAgent', label: '2. Claim Extraction', desc: 'Breaks response into atomic verifiable assertions' },
              { name: 'EvidenceRetrievalAgent', label: '3. Evidence Retrieval', desc: 'Retrieves reference & ChromaDB RAG embeddings' },
              { name: 'HallucinationDetectionAgent', label: '4. Hallucination Detection', desc: 'Evaluates claim grounding against evidence' },
              { name: 'EvidenceVerificationAgent', label: '5. Independent Verification', desc: 'Audits claims for exaggerations or false citations' },
              { name: 'EvaluationAgent', label: '6. Evidence Metrics', desc: 'Computes support rate and contradiction scores' }
            ].map((stg, i) => {
              const isDone = result != null;
              const isWorking = running;

              return (
                <div
                  key={i}
                  style={{
                    background: '#040711',
                    border: '1px solid var(--line)',
                    borderRadius: 6,
                    padding: '8px 12px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}
                >
                  <div>
                    <div style={{ fontSize: 12, fontWeight: 600, color: '#f0f4f8' }}>{stg.label}</div>
                    <div style={{ fontSize: 10, color: 'var(--mut)' }}>{stg.desc}</div>
                  </div>

                  <span
                    style={{
                      fontSize: 10,
                      fontWeight: 700,
                      color: isDone ? '#22e5c8' : isWorking ? 'var(--cy)' : 'var(--mut)',
                      padding: '2px 8px',
                      borderRadius: 10,
                      background: isDone ? 'rgba(34, 229, 200, 0.1)' : 'transparent'
                    }}
                  >
                    {isDone ? 'COMPLETED' : isWorking ? 'ACTIVE...' : 'STANDBY'}
                  </span>
                </div>
              );
            })}
          </div>

          {result && (
            <div style={{ marginTop: 'auto', background: 'rgba(0, 229, 255, 0.05)', border: '1px solid rgba(0, 229, 255, 0.2)', borderRadius: 8, padding: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <span style={{ fontSize: 11, color: 'var(--mut)' }}>Overall Determination:</span>
                <span style={{ fontSize: 12, fontWeight: 800, color: getStatusColor(result.evaluation_status) }}>
                  {result.evaluation_status}
                </span>
              </div>
              <div style={{ fontSize: 11, color: '#c0d2e5' }}>{result.summary}</div>
            </div>
          )}
        </div>
      </div>

      {/* ── Model Comparison Output (if in Compare Mode) ────────────────── */}
      {comparisonResults && (
        <div className="glass" style={{ padding: 18 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
            <h3 style={{ fontSize: 15, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <SplitSquareVertical size={16} color="var(--cy)" /> Multi-Model Comparison Results
            </h3>
            {comparisonResults.winning_model && (
              <span style={{ fontSize: 11, color: '#22e5c8', background: 'rgba(34, 229, 200, 0.12)', border: '1px solid #22e5c8', padding: '2px 8px', borderRadius: 12 }}>
                Top Grounded Model: {comparisonResults.winning_model}
              </span>
            )}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 14 }}>
            {comparisonResults.runs.map((r: any, idx: number) => (
              <div key={idx} style={{ background: '#040711', border: '1px solid var(--line)', borderRadius: 8, padding: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <span style={{ fontWeight: 700, fontSize: 12, color: 'var(--cy)' }}>{r.target_model}</span>
                  <span style={{ fontSize: 11, fontWeight: 700, color: getStatusColor(r.evaluation_status) }}>
                    {r.evaluation_status}
                  </span>
                </div>

                <div className="mono" style={{ fontSize: 11, color: '#d8e6f2', background: 'rgba(255,255,255,0.02)', padding: 10, borderRadius: 6, maxHeight: 120, overflowY: 'auto', marginBottom: 10 }}>
                  {r.generated_response}
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 6, textAlign: 'center', fontSize: 10 }}>
                  <div style={{ background: 'rgba(255,255,255,0.03)', padding: 6, borderRadius: 4 }}>
                    <div style={{ color: 'var(--mut)' }}>Support Rate</div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#22e5c8' }}>{r.metrics?.support_rate}%</div>
                  </div>
                  <div style={{ background: 'rgba(255,255,255,0.03)', padding: 6, borderRadius: 4 }}>
                    <div style={{ color: 'var(--mut)' }}>Contradiction</div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--red)' }}>{r.metrics?.contradiction_rate}%</div>
                  </div>
                  <div style={{ background: 'rgba(255,255,255,0.03)', padding: 6, borderRadius: 4 }}>
                    <div style={{ color: 'var(--mut)' }}>Duration</div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#fff' }}>{Math.round(r.execution_duration_ms)} ms</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Single Evaluation Result Details ────────────────────────────── */}
      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Generated Response Card */}
          <div className="glass" style={{ padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--cy)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Actual Generated Response ({result.target_model})
              </span>
              <span style={{ fontSize: 11, color: 'var(--mut)' }}>
                Latency: {Math.round(result.execution_duration_ms)} ms
              </span>
            </div>
            <div className="mono" style={{ background: '#040711', border: '1px solid var(--line)', borderRadius: 6, padding: 12, fontSize: 12, color: '#f0f4f8', whiteSpace: 'pre-wrap' }}>
              {result.generated_response}
            </div>
          </div>

          {/* Evidence-Based Metrics Row */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 12 }}>
            {[
              { label: 'Total Claims', value: result.metrics.total_claims, color: '#fff' },
              { label: 'Support Rate', value: `${result.metrics.support_rate}%`, color: '#22e5c8', desc: `${result.metrics.supported_claims} supported` },
              { label: 'Contradiction Rate', value: `${result.metrics.contradiction_rate}%`, color: 'var(--red)', desc: `${result.metrics.contradicted_claims} contradicted` },
              { label: 'Unsupported Rate', value: `${result.metrics.unsupported_rate}%`, color: '#ffb020', desc: `${result.metrics.unsupported_claims} unsupported` },
              { label: 'Evidence Coverage', value: `${result.metrics.evidence_coverage}%`, color: 'var(--cy)', desc: 'Claims with evidence' }
            ].map((m, i) => (
              <div key={i} className="glass" style={{ padding: 12, textAlign: 'center' }}>
                <div style={{ fontSize: 10, color: 'var(--mut)', textTransform: 'uppercase', marginBottom: 4 }}>{m.label}</div>
                <div style={{ fontSize: 18, fontWeight: 800, color: m.color }}>{m.value}</div>
                {m.desc && <div style={{ fontSize: 9, color: 'var(--mut)', marginTop: 2 }}>{m.desc}</div>}
              </div>
            ))}
          </div>

          {/* Extracted Factual Claims Breakdown */}
          <div className="glass" style={{ padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ fontSize: 14, margin: 0, display: 'flex', alignItems: 'center', gap: 6 }}>
                <CheckCircle2 size={16} color="var(--cy)" /> Claim-by-Claim Evidence Evaluation ({result.claims.length})
              </h3>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {result.claims.map((claim, idx) => (
                <div
                  key={claim.claim_id}
                  style={{
                    background: '#040711',
                    border: `1px solid ${claim.classification === 'SUPPORTED' ? '#22e5c866' : claim.classification === 'CONTRADICTED' ? 'var(--red)' : claim.classification === 'UNSUPPORTED' ? '#ffb02066' : 'var(--line)'}`,
                    borderRadius: 8,
                    padding: 12,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 10 }}>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'baseline' }}>
                      <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--mut)' }}>#{idx + 1}</span>
                      <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: '#f0f4f8' }}>
                        "{claim.claim_text}"
                      </span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
                      <span
                        style={{
                          fontSize: 10,
                          fontWeight: 700,
                          color: getStatusColor(claim.classification),
                          border: `1px solid ${getStatusColor(claim.classification)}`,
                          background: `${getStatusColor(claim.classification)}18`,
                          padding: '2px 8px',
                          borderRadius: 12
                        }}
                      >
                        {claim.classification}
                      </span>
                      <span style={{ fontSize: 10, color: 'var(--mut)' }}>
                        ({Math.round(claim.confidence * 100)}% conf)
                      </span>
                    </div>
                  </div>

                  <div style={{ fontSize: 11, color: '#a0b3c6', lineHeight: 1.4 }}>
                    <b style={{ color: 'var(--cy)' }}>Analysis:</b> {claim.explanation}
                  </div>

                  {claim.evidence_items && claim.evidence_items.length > 0 && (
                    <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: 6, marginTop: 4 }}>
                      <div style={{ fontSize: 10, color: 'var(--mut)', marginBottom: 4, textTransform: 'uppercase' }}>
                        Retrieved Evidence Sources:
                      </div>
                      {claim.evidence_items.map((ev, ei) => (
                        <div key={ei} style={{ fontSize: 10, color: '#8899aa', background: 'rgba(255,255,255,0.02)', padding: '4px 8px', borderRadius: 4, marginBottom: 3 }}>
                          <span style={{ color: 'var(--cy)', fontWeight: 600 }}>[{ev.source}]</span>: {ev.evidence_text}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
