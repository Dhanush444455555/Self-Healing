import { useState } from 'react'
import { Check, ShieldCheck, Undo2 } from 'lucide-react'
import type { SwarmState } from '../types'

interface Props { s: SwarmState; onDecide: (k: 'approved' | 'rejected', reviewer: string, comment: string) => void }

export function GatekeeperBanner({ s, onDecide }: Props) {
  const [reviewer, setReviewer] = useState('Admin'), [comment, setComment] = useState('')
  const pass = s.regression ? Math.round((s.regression.pass / Math.max(1, s.regression.total)) * 100) : 100
  return (
    <div className="banner" role="alertdialog" aria-label="Human sign-off required">
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', color: 'var(--amb)', fontWeight: 700 }}>
        <ShieldCheck size={20} />Self-Healing Patch Verified in Sandbox ({pass}% Regression Pass). Human Sign-Off Required.
      </div>
      <div className="row" style={{ justifyContent: 'flex-start', margin: '10px 0' }}>
        <input className="inp" value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="Reviewer name" aria-label="Reviewer name" style={{ width: 160 }} />
        <input className="inp" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Comment or rejection reason (optional)" aria-label="Comment" style={{ flex: 1, minWidth: 200 }} />
      </div>
      <div className="row" style={{ justifyContent: 'flex-start' }}>
        <button className="btn grn" onClick={() => onDecide('approved', reviewer || 'Admin', comment)} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}><Check size={14} />Approve &amp; Promote to Production</button>
        <button className="btn red" onClick={() => onDecide('rejected', reviewer || 'Admin', comment)} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}><Undo2 size={14} />Reject &amp; Rollback</button>
      </div>
    </div>
  )
}
