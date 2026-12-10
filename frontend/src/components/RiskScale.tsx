import type { Thresholds } from '../api/types'
import { percent, formatProbability } from '../lib/format'

/**
 * Probability scale with the model's real risk zones (thresholds chosen on the
 * validation split) and a marker at the calibrated probability of this message.
 */
export function RiskScale({ probability, thresholds }: { probability: number; thresholds: Thresholds }) {
  const zones = [
    { from: 0, to: thresholds.low, className: 'bg-low', label: 'низкий' },
    { from: thresholds.low, to: thresholds.high, className: 'bg-medium', label: 'средний' },
    { from: thresholds.high, to: 1, className: 'bg-high', label: 'высокий' },
  ]
  const position = Math.min(Math.max(probability, 0), 1) * 100
  return (
    <figure className="w-full">
      <div className="relative pt-7">
        <div
          className="absolute top-0 -translate-x-1/2 whitespace-nowrap text-sm font-semibold"
          style={{ left: `clamp(2.5rem, ${position}%, calc(100% - 2.5rem))` }}
        >
          {formatProbability(probability)}
        </div>
        <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full" aria-hidden>
          {zones.map((zone) => (
            <div
              key={zone.label}
              className={`${zone.className} opacity-80`}
              style={{ width: `${(zone.to - zone.from) * 100}%` }}
            />
          ))}
        </div>
        <div
          className="absolute top-5 h-6 w-1 -translate-x-1/2 rounded-full bg-ink ring-2 ring-surface"
          style={{ left: `${position}%` }}
          aria-hidden
        />
        <div
          className="absolute top-6 h-4 w-px -translate-x-1/2 bg-ink/40"
          style={{ left: `${thresholds.decision * 100}%` }}
          title={`Порог классификации ${percent(thresholds.decision)}`}
          aria-hidden
        />
      </div>
      <figcaption className="mt-2 text-xs text-muted">
        <div className="flex justify-between" aria-hidden>
          <span>0%</span>
          <span>100%</span>
        </div>
        <p className="mt-1 text-center">
          Зоны риска: низкий &lt; {percent(thresholds.low)} ≤ средний &lt; {percent(thresholds.high)} ≤ высокий
        </p>
      </figcaption>
    </figure>
  )
}
