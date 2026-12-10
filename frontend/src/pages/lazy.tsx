import { Suspense, lazy } from 'react'
import { Loading } from '../components/ui'

// Chart-heavy pages are loaded on demand to keep the initial bundle small.
const Model = lazy(() => import('./ModelPage').then((m) => ({ default: m.ModelPage })))
const Statistics = lazy(() => import('./StatisticsPage').then((m) => ({ default: m.StatisticsPage })))

export function LazyModelPage() {
  return <Suspense fallback={<Loading />}><Model /></Suspense>
}

export function LazyStatisticsPage() {
  return <Suspense fallback={<Loading />}><Statistics /></Suspense>
}
