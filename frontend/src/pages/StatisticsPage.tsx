import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { DailyChart } from '../components/charts'
import { RiskBars } from '../components/RiskBars'
import { EmptyState, ErrorState, Loading, PageHeader, Panel, Stat } from '../components/ui'
import { decimal, integer, percent } from '../lib/format'
import { useAsync } from '../lib/useAsync'

export function StatisticsPage() {
  const [days, setDays] = useState(30)
  const { data, error, loading, reload } = useAsync(() => api.statistics(days), [days])
  const maxIndicator = Math.max(1, ...(data?.indicator_frequency.map((i) => i.count) ?? [1]))
  return (
    <>
      <PageHeader title="Статистика проверок">
        Сводка по проверкам, сохранённым в истории. Это статистика использования системы, а не
        качество модели — метрики качества приведены на странице{' '}
        <Link to="/model" className="text-signal underline">«Модель ИИ»</Link>.
      </PageHeader>
      {error && <ErrorState error={error} onRetry={reload} />}
      {loading && !data && <Loading />}
      {data && data.total === 0 && (
        <EmptyState title="Пока нет сохранённых проверок">
          Статистика появится после первых проверок на странице{' '}
          <Link to="/analyze" className="text-signal underline">анализа</Link>.
        </EmptyState>
      )}
      {data && data.total > 0 && (
        <div className="space-y-6">
          <Panel>
            <dl className="grid grid-cols-2 gap-6 md:grid-cols-4">
              <Stat label="Всего проверок" value={integer(data.total)} />
              <Stat label="Фишинг" value={integer(data.phishing)} hint={percent(data.phishing / data.total)} />
              <Stat label="Легитимные" value={integer(data.legitimate)} hint={percent(data.legitimate / data.total)} />
              <Stat
                label="Среднее время анализа"
                value={data.average_processing_time_ms !== null ? `${decimal(data.average_processing_time_ms, 1)} мс` : '—'}
              />
            </dl>
          </Panel>
          <Panel
            title="Динамика проверок"
            actions={
              <select aria-label="Период" value={days} onChange={(e) => setDays(Number(e.target.value))}
                className="rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm">
                <option value={7}>7 дней</option>
                <option value={30}>30 дней</option>
                <option value={90}>90 дней</option>
              </select>
            }
          >
            <DailyChart data={data.daily} />
          </Panel>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Panel title="Уровни риска">
              <RiskBars counts={data.by_risk_level} />
            </Panel>
            <Panel title="Частота индикаторов" description="Сколько проверок содержали каждый индикатор.">
              {data.indicator_frequency.length === 0 ? (
                <p className="text-sm text-muted">Индикаторы не встречались.</p>
              ) : (
                <ul className="space-y-2">
                  {data.indicator_frequency.map((item) => (
                    <li key={item.id} className="grid grid-cols-[minmax(0,12rem)_minmax(0,1fr)_3rem] items-center gap-3 text-sm">
                      <span className="truncate" title={item.title}>{item.title}</span>
                      <span className="h-2 rounded-full bg-sunken">
                        <span className="block h-2 rounded-full bg-signal" style={{ width: `${(item.count / maxIndicator) * 100}%` }} />
                      </span>
                      <span className="text-right text-muted">{integer(item.count)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </div>
      )}
    </>
  )
}
