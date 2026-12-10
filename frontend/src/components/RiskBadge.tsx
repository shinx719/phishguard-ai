import { ShieldAlert, ShieldCheck, ShieldQuestion } from 'lucide-react'
import type { RiskLevel } from '../api/types'
import { RISK_LABEL } from '../lib/format'

const STYLE: Record<RiskLevel, string> = {
  low: 'bg-low-soft text-low',
  medium: 'bg-medium-soft text-medium',
  high: 'bg-high-soft text-high',
}
const ICON = { low: ShieldCheck, medium: ShieldQuestion, high: ShieldAlert }

/** Risk is always shown as icon + text + colour, never colour alone. */
export function RiskBadge({ level, size = 'sm' }: { level: RiskLevel; size?: 'sm' | 'lg' }) {
  const Icon = ICON[level]
  const sizing = size === 'lg' ? 'px-3 py-1.5 text-base' : 'px-2 py-0.5 text-xs'
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-medium ${STYLE[level]} ${sizing}`}>
      <Icon className={size === 'lg' ? 'size-5' : 'size-3.5'} aria-hidden />
      {RISK_LABEL[level]}
    </span>
  )
}
