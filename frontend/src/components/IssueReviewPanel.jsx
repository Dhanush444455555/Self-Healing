import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';
import DiffViewer from './DiffViewer';

const STATUS_META = {
  awaiting_approval: { label: 'Awaiting Approval', color: 'var(--amb)' },
  approved: { label: 'Approved', color: 'var(--grn)' },
  rejected: { label: 'Rejected', color: 'var(--red)' },
  alternative_requested: { label: 'Alternative Requested', color: 'var(--cy)' },
  patch_applied: { label: 'Patch Applied', color: 'var(--grn)' },
  validation_running: { label: 'Validation Running', color: 'var(--cy)' },
  validation_passed: { label: 'Validation Passed', color: 'var(--grn)' },
  validation_failed: { label: 'Validation Failed', color: 'var(--red)' },
};

const QUICK_QUESTIONS = [
  'Why did this happen?',
  'Explain this code',
  'Why is this solution better?',
  'Can I use another approach?',
  'What happens if I do not fix it?',
  'How can I test the repair?',
];

export default function IssueReviewPanel({ projectId, runId }) {
  const [data, setData] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [checkedIds, setCheckedIds] = useState({});
  const [showDiff, setShowDiff] = useState(true);
  const [feedback, setFeedback] = useState('');
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const [statusMsg, setStatusMsg] = useState(null);

  const loadIssues = useCallback(async () => {
    if (!projectId) return;
    try {
      const res = await api.getProjectIssues(projectId, runId);
      setData(res);
      if (res.issues?.length && !selectedId) {
        setSelectedId(res.issues[0].issue_id);
      }
    } catch (e) {
      setErr(e.message);
    }
  }, [projectId, runId, selectedId]);

  useEffect(() => {
    loadIssues();
  }, [loadIssues]);

  if (!projectId) {
    return (
      <div className="glass">
        <div className="empty">
          Upload and analyze a project ZIP to inspect AI-generated error explanations, repair recommendations, and developer approvals.
        </div>
      </div>
    );
  }

  const issues = data?.issues || [];
  const active = issues.find((i) => i.issue_id === selectedId) || issues[0];
  const sev = data?.severity_counts || {};
  const exportReady = issues.some((i) => i.patch_applied && i.approval_status === 'validation_passed');

  const runAction = async (fn, label) => {
    setBusy(true);
    setErr(null);
    setStatusMsg(label);
    try {
      await fn();
      await loadIssues();
      setStatusMsg(null);
    } catch (e) {
      setErr(e.message);
      setStatusMsg(null);
    } finally {
      setBusy(false);
    }
  };

  const handleBatchApprove = () => {
    const ids = Object.keys(checkedIds).filter((k) => checkedIds[k]);
    if (!ids.length) return;
    runAction(() => api.approveSelectedIssues(projectId, ids), 'Applying & validating selected patches...');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* A. Analysis Results Summary */}
      <div className="glass">
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
          <h3 style={{ margin: 0, fontSize: 16 }}>Project Analysis &amp; Developer Approval ({projectId})</h3>
          <div className="row" style={{ gap: 8 }}>
            <button className="btn sm" onClick={loadIssues} disabled={busy}>
              Refresh
            </button>
            {exportReady && (
              <a className="btn sm grn" href={api.exportRepairedUrl(projectId)} download>
                Export Repaired ZIP
              </a>
            )}
          </div>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, fontSize: 13 }}>
          <span>Total Issues: <b>{data?.total || 0}</b></span>
          <span style={{ color: 'var(--red)' }}>Critical: <b>{sev.CRITICAL || 0}</b></span>
          <span style={{ color: 'var(--amb)' }}>High: <b>{sev.HIGH || 0}</b></span>
          <span style={{ color: 'var(--cy)' }}>Medium: <b>{sev.MEDIUM || 0}</b></span>
          <span style={{ color: 'var(--mut)' }}>Low: <b>{sev.LOW || 0}</b></span>
          <span>Confirmed: <b>{data?.confirmed_count || 0}</b></span>
          <span>Potential: <b>{data?.potential_count || 0}</b></span>
        </div>
      </div>

      {err && <div className="glass err">{err}</div>}
      {statusMsg && <div className="glass" style={{ color: 'var(--cy)' }}>{statusMsg}</div>}

      {issues.length === 0 ? (
        <div className="glass empty">No issues recorded yet for this project. Start analysis or refresh once forensics completes.</div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '280px 1fr', gap: 14 }}>
          {/* Issue List + Multi-select */}
          <div className="glass" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <b style={{ fontSize: 13 }}>Detected Issues</b>
              <button
                className="btn sm grn"
                disabled={busy || !Object.values(checkedIds).some(Boolean)}
                onClick={handleBatchApprove}
              >
                Approve Selected
              </button>
            </div>
            {issues.map((iss) => {
              const meta = STATUS_META[iss.approval_status] || { label: iss.approval_status, color: 'var(--mut)' };
              const isSel = active?.issue_id === iss.issue_id;
              return (
                <div
                  key={iss.issue_id}
                  onClick={() => setSelectedId(iss.issue_id)}
                  style={{
                    padding: 10,
                    borderRadius: 8,
                    cursor: 'pointer',
                    border: `1px solid ${isSel ? 'var(--cy)' : 'var(--line)'}`,
                    background: isSel ? 'rgba(0,229,255,0.08)' : 'rgba(255,255,255,0.02)',
                  }}
                >
                  <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
                    <label onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <input
                        type="checkbox"
                        checked={!!checkedIds[iss.issue_id]}
                        onChange={(e) => setCheckedIds({ ...checkedIds, [iss.issue_id]: e.target.checked })}
                      />
                      <span className="mono" style={{ fontSize: 11, color: 'var(--red)' }}>{iss.severity}</span>
                    </label>
                    <span className="mono" style={{ fontSize: 10, color: meta.color }}>{meta.label}</span>
                  </div>
                  <div style={{ fontSize: 13, fontWeight: 600, marginTop: 4 }}>{iss.title}</div>
                  <div className="mono" style={{ fontSize: 11, color: 'var(--mut)' }}>
                    {iss.file_path}{iss.line_number ? `:${iss.line_number}` : ''} • {iss.confirmed ? 'Confirmed' : 'Potential'}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Active Issue Detail: Explanation, Recommendation, Approval, Ask AI */}
          {active && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              {/* C. Developer Approval Panel */}
              <div className="glass" style={{ borderColor: (STATUS_META[active.approval_status] || {}).color }}>
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                  <div>
                    <h3 style={{ margin: 0, fontSize: 16 }}>{active.title}</h3>
                    <div className="mono" style={{ fontSize: 12, color: 'var(--mut)' }}>
                      {active.file_path}{active.line_number ? `:${active.line_number}` : ''} • Patch: {active.recommendation?.patch_id || 'Pending'}
                    </div>
                  </div>
                  <span className="badge" style={{ color: (STATUS_META[active.approval_status] || {}).color, borderColor: (STATUS_META[active.approval_status] || {}).color }}>
                    {(STATUS_META[active.approval_status] || {}).label}
                  </span>
                </div>

                <div className="row" style={{ justifyContent: 'flex-start', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
                  <button
                    className="btn grn"
                    disabled={busy || !active.recommendation || active.patch_applied}
                    onClick={() => runAction(
                      () => api.approveIssue(projectId, active.issue_id, { reviewer: 'Developer', patch_id: active.recommendation?.patch_id }),
                      'Applying approved patch & running sandbox validation...'
                    )}
                  >
                    Approve Solution
                  </button>
                  <button
                    className="btn red"
                    disabled={busy || active.patch_applied}
                    onClick={() => runAction(
                      () => api.rejectIssue(projectId, active.issue_id, { reviewer: 'Developer', comment: feedback || 'Rejected by developer' }),
                      'Recording rejection...'
                    )}
                  >
                    Reject Solution
                  </button>
                  <button
                    className="btn"
                    disabled={busy || active.patch_applied}
                    onClick={() => runAction(
                      () => api.requestAlternative(projectId, active.issue_id, feedback || 'Provide an alternative approach'),
                      'Asking NVIDIA Nemotron for alternative solution...'
                    )}
                  >
                    Request Alternative Solution
                  </button>
                  <button className="btn" onClick={() => setShowDiff((v) => !v)}>
                    {showDiff ? 'Hide Diff' : 'View Diff'}
                  </button>
                </div>

                <input
                  className="inp"
                  value={feedback}
                  onChange={(e) => setFeedback(e.target.value)}
                  placeholder="Optional rejection reason or alternative-solution feedback..."
                  style={{ width: '100%', marginTop: 10 }}
                />

                {active.validation_results && (
                  <div className="mono" style={{ marginTop: 10, padding: 10, borderRadius: 6, background: '#05060a', fontSize: 12 }}>
                    <b style={{ color: active.validation_results.passed ? 'var(--grn)' : 'var(--red)' }}>
                      Sandbox Validation: {active.validation_results.gatekeeper_verdict}
                    </b>
                    {active.validation_results.stdout && <pre className="pre">{active.validation_results.stdout}</pre>}
                    {active.validation_results.stderr && <pre className="pre err">{active.validation_results.stderr}</pre>}
                  </div>
                )}
              </div>

              {/* B. Intelligent Error Explanation */}
              <div className="glass">
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                  <h4 style={{ margin: 0 }}>Error Explanation (NVIDIA Nemotron)</h4>
                  <button
                    className="btn sm"
                    disabled={busy}
                    onClick={() => runAction(() => api.explainIssue(projectId, active.issue_id), 'Generating explanation...')}
                  >
                    Regenerate Explanation
                  </button>
                </div>
                {active.explanation ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
                    <div><b>Overview:</b> {active.explanation.error_overview}</div>
                    <div><b>What Happened:</b> {active.explanation.what_happened}</div>
                    <div><b>Root Cause:</b> {active.explanation.root_cause}</div>
                    <div><b>Why Is It Wrong:</b> {active.explanation.why_it_is_wrong}</div>
                    <div><b>Impact:</b> {active.explanation.impact}</div>
                    <div><b>Why This Solution:</b> {active.explanation.why_this_solution}</div>
                    <div><b>Validation Plan:</b> {active.explanation.validation_plan}</div>
                    <div>
                      <b>Confidence:</b> {Math.round((active.explanation.confidence_and_evidence?.confidence_score || 0) * 100)}%
                      {active.explanation.confidence_and_evidence?.is_mock && ' (Mock Mode)'}
                    </div>
                  </div>
                ) : (
                  <div className="empty">Explanation not generated yet. Click Regenerate Explanation.</div>
                )}
              </div>

              {/* Recommendation & Diff */}
              {active.recommendation && (
                <div className="glass">
                  <h4 style={{ margin: '0 0 8px' }}>Recommended Solution</h4>
                  <div style={{ fontSize: 13, marginBottom: 8 }}>
                    <b>Rationale:</b> {active.recommendation.rationale}
                  </div>
                  {active.recommendation.side_effects?.length > 0 && (
                    <div style={{ fontSize: 13, marginBottom: 8 }}>
                      <b>Possible Side Effects:</b> {active.recommendation.side_effects.join('; ')}
                    </div>
                  )}
                  {showDiff && <DiffViewer diff={active.recommendation.unified_diff} />}
                </div>
              )}

              {/* D. Follow-up AI Questions */}
              <div className="glass">
                <h4 style={{ margin: '0 0 8px' }}>Ask AI About This Error</h4>
                <div className="row" style={{ justifyContent: 'flex-start', gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
                  {QUICK_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      className="btn sm"
                      disabled={busy}
                      onClick={() => runAction(() => api.askIssueAI(projectId, active.issue_id, q), 'Asking NVIDIA Nemotron...')}
                    >
                      {q}
                    </button>
                  ))}
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <input
                    className="inp"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="Ask a custom question about this error or fix..."
                    style={{ flex: 1 }}
                  />
                  <button
                    className="btn"
                    disabled={busy || !question.trim()}
                    onClick={() => {
                      const q = question.trim();
                      setQuestion('');
                      runAction(() => api.askIssueAI(projectId, active.issue_id, q), 'Asking NVIDIA Nemotron...');
                    }}
                  >
                    Ask AI
                  </button>
                </div>
                {active.qa_history?.length > 0 && (
                  <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {active.qa_history.map((qa, idx) => (
                      <div key={idx} style={{ padding: 8, borderRadius: 6, background: '#05060a', fontSize: 13 }}>
                        <div style={{ color: 'var(--cy)', fontWeight: 600 }}>Q: {qa.question}</div>
                        <div style={{ marginTop: 4, whiteSpace: 'pre-wrap' }}>{qa.answer}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
