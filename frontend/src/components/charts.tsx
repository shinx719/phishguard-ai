import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useChartColors } from '../lib/chartColors'
import { shortDate } from '../lib/format'

function useAxis() {
  const c = useChartColors()
  return {
    c,
    tick: { fill: c.muted, fontSize: 12 },
    tooltip: {
      contentStyle: { background: c.surface, border: `1px solid ${c.line}`, borderRadius: 8, color: c.ink, fontSize: 13 },
      labelStyle: { color: c.ink, fontWeight: 600 },
      cursor: { fill: c['chart-grid'], opacity: 0.4 },
    },
  }
}

export function DailyChart({ data }: { data: { date: string; phishing: number; legitimate: number }[] }) {
  const { c, tick, tooltip } = useAxis()
  return (
    <div className="h-64" role="img" aria-label="Количество проверок по дням: фишинговые и легитимные">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
          <CartesianGrid vertical={false} stroke={c['chart-grid']} />
          <XAxis dataKey="date" tickFormatter={shortDate} tick={tick} tickLine={false} axisLine={false} minTickGap={16} />
          <YAxis allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
          <Tooltip {...tooltip} labelFormatter={(d) => shortDate(String(d))} />
          <Legend wrapperStyle={{ fontSize: 13, color: c.muted }} />
          <Bar dataKey="legitimate" name="Легитимные" stackId="a" fill={c['chart-legit']} stroke={c.surface} strokeWidth={1} />
          <Bar dataKey="phishing" name="Фишинг" stackId="a" fill={c['chart-phish']} stroke={c.surface} strokeWidth={1} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function MetricBars({ data, metrics }: { data: Record<string, string | number>[]; metrics: { key: string; name: string }[] }) {
  const { c, tick, tooltip } = useAxis()
  const series = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac']
  const seriesDark = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b']
  const palette = document.documentElement.classList.contains('dark') ? seriesDark : series
  const values = data.flatMap((row) => metrics.map((m) => Number(row[m.key])))
  const min = Math.max(0, Math.floor((Math.min(...values) - 0.02) * 50) / 50)
  return (
    <div className="h-72" role="img" aria-label="Сравнение метрик моделей">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke={c['chart-grid']} />
          <XAxis dataKey="model" tick={tick} tickLine={false} axisLine={false} interval={0} />
          <YAxis domain={[min, 1]} tick={tick} tickLine={false} axisLine={false} tickFormatter={(v) => Number(v).toFixed(2)} />
          <Tooltip {...tooltip} formatter={(v) => Number(v).toFixed(4)} />
          <Legend wrapperStyle={{ fontSize: 13, color: c.muted }} />
          {metrics.map((m, i) => (
            <Bar key={m.key} dataKey={m.key} name={m.name} fill={palette[i]} stroke={c.surface} strokeWidth={2} radius={[4, 4, 0, 0]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
