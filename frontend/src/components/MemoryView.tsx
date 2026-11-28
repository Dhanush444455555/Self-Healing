import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Database, Search } from 'lucide-react'
import { api, asHits, asRuns } from '../services/api'

const PAGE = 8
const SC: Record<string, string> = { completed: 'var(--grn)', running: 'var(--cy)', awaiting_approval: 'var(--amb)', failed: 'var(--red)', rejected: 'var(--red)' }
const Err = ({ e }: { e: any }) => <div className="empty err">{e?.message ?? 'Request failed'}. Start the FastAPI backend on port 8000 and retry.</div>

export function MemoryView() {
  const [q, setQ] = useState(''), [page, setPage] = useState(0)
  const search = useMutation({ mutationFn: (query: string) => api.ragSearch(query, 5) })
  const rag = useQuery({ queryKey: ['rag-status'], queryFn: api.ragStatus, retry: false })
  const cols = useQuery({ queryKey: ['rag-cols'], queryFn: api.ragCollections, retry: false })
  const db = useQuery({ queryKey: ['db-status'], queryFn: api.dbStatus, retry: false })
  const runs = useQuery({ queryKey: ['runs', page], queryFn: () => api.runs(PAGE, page * PAGE), retry: false, placeholderData: (p) => p })
  const hits = asHits(search.data), list = asRuns(runs.data)
  const names = Array.isArray(cols.data) ? cols.data : cols.data?.collections ?? []
  const state = (v: any) => (v?.connected ?? v?.healthy ?? v?.status === 'ok') ? 'var(--grn)' : 'var(--amb)'

  return (
    <>
      <h2>Failure memory and database</h2>
      <div className="glass">
        <h3 style={{ fontSize: 14, marginBottom: 8 }}>Search past failures (ChromaDB)</h3>
        <form onSubmit={(e) => { e.preventDefault(); if (q.trim()) search.mutate(q.trim()) }} className="row" style={{ justifyContent: 'flex-start', flexWrap: 'nowrap' }}>
          <input className="inp" style={{ flex: 1 }} value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. prompt injection bypassed sanitize()" aria-label="Failure search query" />
          <button className="btn" type="submit" disabled={!q.trim() || search.isPending} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}><Search size={14} />Search</button>
        </form>
        <div style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
          {search.isPending && <><div className="skel" /><div className="skel" /></>}
          {search.isError && <Err e={search.error} />}
          {search.isSuccess && !hits.length && <div className="empty">No similar failures stored yet.</div>}
          {hits.map((h, i) => {
            const sc = h.score ?? (h.distance != null ? 1 - h.distance : undefined), md = h.metadata ?? {}
            return <div key={h.id ?? i} className="glass" style={{ padding: 12 }}>
              <div className="row" style={{ justifyContent: 'space-between' }}><b>{md.failure_type ?? md.type ?? `Match ${i + 1}`}</b>{sc != null && <span className="badge" style={{ color: 'var(--cy)', borderColor: 'var(--cy)' }}>similarity {sc.toFixed(2)}</span>}</div>
              <div className="mono" style={{ color: 'var(--mut)', marginTop: 6, wordBreak: 'break-word' }}>{h.document ?? h.text ?? JSON.stringify(md)}</div>
            </div>
          })}
        </div>
      </div>

      <div className="cards">
        <div className="glass"><small style={{ color: 'var(--mut)' }}>Vector store</small>
          {rag.isLoading ? <div className="skel" style={{ marginTop: 8 }} /> : rag.isError ? <div className="err mono" style={{ marginTop: 6 }}>Offline</div>
            : <div className="mono" style={{ marginTop: 6 }}><span className="dot" style={{ color: state(rag.data), marginRight: 6 }} />{rag.data?.collection ?? 'failure_memory'}: {rag.data?.count ?? rag.data?.documents ?? '-'} docs{rag.data?.embedding_model && <div style={{ color: 'var(--mut)' }}>{rag.data.embedding_model}</div>}</div>}
          {names.length > 0 && <div className="mono" style={{ color: 'var(--mut)', marginTop: 6 }}>Collections: {names.map((c: any) => c.name ?? c).join(', ')}</div>}</div>
        <div className="glass"><small style={{ color: 'var(--mut)', display: 'inline-flex', gap: 6, alignItems: 'center' }}><Database size={13} />Database</small>
          {db.isLoading ? <div className="skel" style={{ marginTop: 8 }} /> : db.isError ? <div className="err mono" style={{ marginTop: 6 }}>Offline</div>
            : <div className="mono" style={{ marginTop: 6 }}><span className="dot" style={{ color: state(db.data), marginRight: 6 }} />{db.data?.dialect ?? 'unknown'} {db.data?.connected === false ? '(disconnected)' : '(connected)'}
              {Array.isArray(db.data?.tables) && <div style={{ color: 'var(--mut)' }}>{db.data.tables.length} tables: {db.data.tables.map((t: any) => t.name ?? t).join(', ')}</div>}</div>}</div>
      </div>

      <div className="glass" style={{ overflowX: 'auto' }}>
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}><h3 style={{ fontSize: 14 }}>Run history</h3>
          <div className="row" style={{ gap: 6 }}>
            <button className="btn sm" disabled={page === 0} onClick={() => setPage((p) => p - 1)} aria-label="Previous page"><ChevronLeft size={14} /></button>
            <span className="mono">page {page + 1}</span>
            <button className="btn sm" disabled={list.length < PAGE} onClick={() => setPage((p) => p + 1)} aria-label="Next page"><ChevronRight size={14} /></button></div></div>
        {runs.isLoading ? <><div className="skel" /><div className="skel" style={{ marginTop: 8 }} /></> : runs.isError ? <Err e={runs.error} />
          : !list.length ? <div className="empty">No runs stored yet. Launch a swarm to create one.</div>
          : <table className="tbl"><thead><tr><th>Run</th><th>Scenario</th><th>Status</th><th>Duration</th><th>Started</th></tr></thead>
            <tbody>{list.map((r) => <tr key={r.run_id}><td className="mono">{r.run_id}</td><td>{r.scenario ?? '-'}</td>
              <td><span className="badge" style={{ color: SC[r.status] ?? 'var(--mut)', borderColor: SC[r.status] ?? 'var(--line)' }}>{r.status}</span></td>
              <td className="mono">{r.duration_ms != null ? (r.duration_ms / 1000).toFixed(1) + ' s' : '-'}</td><td className="mono">{r.created_at ? new Date(r.created_at).toLocaleString() : '-'}</td></tr>)}</tbody></table>}
      </div>
    </>
  )
}
