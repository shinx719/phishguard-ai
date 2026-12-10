import { ScanSearch } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { RiskBars } from '../components/RiskBars'
import { RiskBadge } from '../components/RiskBadge'
import { EmptyState, ErrorState, Loading, Panel, Stat } from '../components/ui'
import { VERDICT_LABEL, dateTime, decimal, integer, percent, formatProbability } from '../lib/format'
import { useAsync } from '../lib/useAsync'

export function DashboardPage() {
  const stats = useAsync(() => api.statistics(30), [])
  const recent = useAsync(() => api.history({ page: 1, page_size: 5 }), [])
  const health = useAsync(() => api.health(), [])
  const model = useAsync(() => api.modelInfo(), [])

  return (
    <div className="space-y-6">
      <section className="grid grid-cols-1 gap-6 rounded-xl border border-line bg-surface p-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
        <div className="max-w-2xl">
          <h1 className="text-3xl font-semibold tracking-tight">Проверьте сообщение до того, как ответить на него</h1>
          <p className="mt-3 text-muted">
            PhishGuard AI оценивает вероятность фишинга в письме, SMS или сообщении мессенджера
            с помощью модели машинного обучения и показывает, какие слова и приёмы мошенников
            повлияли на результат.
          </p>
        </div>
        <Link to="/analyze" className="inline-flex items-center justify-center gap-2 rounded-md bg-signal px-5 py-3 font-medium text-white hover:brightness-110 dark:text-[#0f1620]">
          <ScanSearch className="size-5" aria-hidden />
          Проверить сообщение
        </Link>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Panel title="Проверки за всё время" className="lg:col-span-2">
          {stats.error && <ErrorState error={stats.error} onRetry={stats.reload} />}
          {stats.loading && !stats.data && <Loading />}
          {stats.data && (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <dl className="grid grid-cols-2 gap-5">
                <Stat label="Всего" value={integer(stats.data.total)} />
                <Stat label="Фишинг" value={integer(stats.data.phishing)}
                  hint={stats.data.total ? percent(stats.data.phishing / stats.data.total) : undefined} />
                <Stat label="Легитимные" value={integer(stats.data.legitimate)} />
                <Stat label="Время анализа" value={stats.data.average_processing_time_ms !== null ? `${decimal(stats.data.average_processing_time_ms, 1)} мс` : '—'} hint="в среднем" />
              </dl>
              <div>
                <h3 className="mb-3 text-sm text-muted">Распределение по уровню риска</h3>
                <RiskBars counts={stats.data.by_risk_level} />
              </div>
            </div>
          )}
        </Panel>

        <Panel title="Состояние системы">
          {health.error && <ErrorState error={health.error} onRetry={health.reload} />}
          {health.data && (
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-muted">API</dt><dd>{health.data.status === 'ok' ? 'работает' : 'ограниченно'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">Модель</dt><dd>{health.data.model_loaded ? `загружена, v${health.data.model_version}` : 'не загружена'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">База данных</dt><dd>{health.data.database ? 'доступна' : 'недоступна'}</dd></div>
              {model.data && (
                <>
                  <div className="flex justify-between gap-3"><dt className="text-muted">Алгоритм</dt><dd className="text-right">{model.data.algorithm}</dd></div>
                  <div className="flex justify-between gap-3"><dt className="text-muted">F1 на тесте</dt><dd>{decimal(model.data.metrics_test.f1, 3)}</dd></div>
                </>
              )}
              {health.data.model_error && <p className="text-high">{health.data.model_error}</p>}
            </dl>
          )}
        </Panel>
      </div>

      <Panel title="Последние проверки" actions={<Link to="/history" className="text-sm text-signal underline">Вся история</Link>}>
        {recent.error && <ErrorState error={recent.error} onRetry={recent.reload} />}
        {recent.data && recent.data.items.length === 0 && (
          <EmptyState title="История пуста">Результаты проверок будут появляться здесь.</EmptyState>
        )}
        {recent.data && recent.data.items.length > 0 && (
          <ul className="divide-y divide-line">
            {recent.data.items.map((item) => (
              <li key={item.id}>
                <Link to={`/history/${item.id}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2.5 text-sm hover:text-signal">
                  <span className="w-40 text-muted">{dateTime(item.created_at)}</span>
                  <span className="w-28 font-medium">{VERDICT_LABEL[item.verdict]}</span>
                  <RiskBadge level={item.risk_level} />
                  <span className="text-muted">{formatProbability(item.phishing_probability)}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  )
}
