import type { RiskLevel } from '../api/types'
import { integer } from '../lib/format'

const RISK_ORDER: RiskLevel[] = ['low', 'medium', 'high']
const RISK_NAME = { low: 'Низкий', medium: 'Средний', high: 'Высокий' }

/** Horizontal proportion bars; each row is labelled, so colour is never the only cue. */
export function RiskBars({ counts }: { counts: Record<RiskLevel, number> }) {
  const total = RISK_ORDER.reduce((sum, k) => sum + counts[k], 0) || 1
  const tone = { low: 'bg-low', medium: 'bg-medium', high: 'bg-high' }
  return (
    <ul className="space-y-3">
      {RISK_ORDER.map((level) => (
        <li key={level} className="grid grid-cols-[5rem_minmax(0,1fr)_4rem] items-center gap-3 text-sm">
          <span>{RISK_NAME[level]}</span>
          <span className="h-2 rounded-full bg-sunken">
            <span className={`block h-2 rounded-full ${tone[level]}`} style={{ width: `${(counts[level] / total) * 100}%` }} />
          </span>
          <span className="text-right text-muted">{integer(counts[level])}</span>
        </li>
      ))}
    </ul>
  )
}
