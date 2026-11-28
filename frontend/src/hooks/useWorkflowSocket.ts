import { useEffect, useRef, useState } from 'react'
import { WS_BASE } from '../services/api'
import type { WsMessage, WsStatus } from '../types'

/**
 * Connects to ws://localhost:8000/ws/runs/{runId} and calls onMessage for every event.
 * Reconnects with exponential back-off (1s, 2s, 4s, 8s ... up to 6 tries).
 */
export function useWorkflowSocket(runId: string | null, onMessage: (m: WsMessage) => void) {
  const [status, setStatus] = useState<WsStatus>('idle')
  const [retries, setRetries] = useState(0)
  const cb = useRef(onMessage)
  cb.current = onMessage

  useEffect(() => {
    if (!runId) { setStatus('idle'); return }
    let ws: WebSocket | null = null
    let closedByUs = false
    let tries = 0
    let timer: number | undefined

    const connect = () => {
      setStatus('connecting')
      ws = new WebSocket(`${WS_BASE}/ws/runs/${runId}`)
      ws.onopen = () => { tries = 0; setRetries(0); setStatus('open') }
      ws.onmessage = (e) => { try { cb.current(JSON.parse(e.data)) } catch { /* ignore malformed frame */ } }
      ws.onerror = () => setStatus('error')
      ws.onclose = () => {
        if (closedByUs) return
        setStatus('closed')
        if (tries < 6) {
          const delay = Math.min(1000 * 2 ** tries, 8000)
          tries += 1
          setRetries(tries)
          timer = window.setTimeout(connect, delay)
        }
      }
    }
    connect()
    return () => { closedByUs = true; window.clearTimeout(timer); ws?.close() }
  }, [runId])

  return { status, retries }
}
