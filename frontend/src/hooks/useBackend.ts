import { useQuery } from '@tanstack/react-query'
import { api } from '../services/api'

export const useHealth = () => useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 8000, retry: false })
export const useMetrics = () => useQuery({ queryKey: ['metrics'], queryFn: api.metrics, refetchInterval: 10000, retry: false })

export const pct = (v?: number) => (v == null ? null : v <= 1 ? v * 100 : v)
