import { useEffect, useState } from 'react'

const NAMES = ['chart-legit', 'chart-phish', 'chart-grid', 'muted', 'ink', 'surface', 'line', 'low', 'medium', 'high', 'signal'] as const
export type ChartColors = Record<(typeof NAMES)[number], string>

function read(): ChartColors {
  const style = getComputedStyle(document.documentElement)
  return Object.fromEntries(NAMES.map((n) => [n, style.getPropertyValue(`--${n}`).trim() || '#888'])) as ChartColors
}

/** Resolved theme colours for SVG charts; updates when the theme class changes. */
export function useChartColors(): ChartColors {
  const [colors, setColors] = useState<ChartColors>(read)
  useEffect(() => {
    const observer = new MutationObserver(() => setColors(read()))
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
    return () => observer.disconnect()
  }, [])
  return colors
}
