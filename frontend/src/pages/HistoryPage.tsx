import { ChevronLeft, ChevronRight, Eye, Search, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type HistoryQuery } from '../api/client'
import type { AppSettings, RiskLevel, Verdict } from '../api/types'
import { RiskBadge } from '../components/RiskBadge'
import { Button, EmptyState, ErrorState, Loading, PageHeader, Panel } from '../components/ui'
import { VERDICT_LABEL, dateTime, integer, formatProbability } from '../lib/format'
import { useAsync } from '../lib/useAsync'

const PAGE_SIZE = 15
const selectClass = 'rounded-md border border-line bg-surface px-2.5 py-2 text-sm'

function SettingsPanel() {
  const [settings, setSettings] = useState<AppSettings | null>(null)
  useEffect(() => {
    api.settings().then(setSettings).catch(() => undefined)
  }, [])
  if (!settings) return null
  const update = (patch: Partial<AppSettings>) =>
    api.saveSettings({ ...settings, ...patch }).then(setSettings)
  return (
    <Panel title="Настройки хранения" description="Применяются ко всем новым проверкам.">
      <div className="space-y-2 text-sm">
        <label className="flex items-center gap-2">
          <input type="checkbox" className="size-4 accent-[var(--signal)]" checked={settings.history_enabled}
            onChange={(e) => update({ history_enabled: e.target.checked })} />
          Вести историю проверок
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" className="size-4 accent-[var(--signal)]" checked={settings.store_text_by_default}
            onChange={(e) => update({ store_text_by_default: e.target.checked })} />
          Предлагать сохранять текст сообщений по умолчанию
        </label>
      </div>
    </Panel>
  )
}

export function HistoryPage() {
  const [query, setQuery] = useState<HistoryQuery>({ page: 1, page_size: PAGE_SIZE })
  const [search, setSearch] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const { data, error, loading, reload } = useAsync(() => api.history(query), [JSON.stringify(query)])

  const setFilter = (patch: Partial<HistoryQuery>) => setQuery((q) => ({ ...q, ...patch, page: 1 }))
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  async function remove(id: number) {
    await api.deleteHistoryItem(id)
    setMessage(`Запись №${id} удалена`)
    reload()
  }
  async function clearAll() {
    if (!window.confirm('Удалить всю историю проверок? Это действие нельзя отменить.')) return
    const { deleted } = await api.clearHistory()
    setMessage(`Удалено записей: ${deleted}`)
    reload()
  }

  return (
    <>
      <PageHeader title="История проверок">
        По умолчанию хранится только результат анализа, без текста сообщения.
      </PageHeader>
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <Panel>
          <form
            className="mb-4 flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              setFilter({ search: search.trim() })
            }}
          >
            <label className="relative min-w-56 flex-1">
              <span className="sr-only">Поиск</span>
              <Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted" aria-hidden />
              <input
                type="search"
                value={search}
                maxLength={100}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Поиск по сохранённому тексту или индикатору"
                className="w-full rounded-md border border-line bg-surface py-2 pl-8 pr-3 text-sm"
              />
            </label>
            <select aria-label="Результат" className={selectClass} value={query.verdict ?? ''}
              onChange={(e) => setFilter({ verdict: e.target.value as Verdict | '' })}>
              <option value="">Все результаты</option>
              <option value="phishing">Фишинг</option>
              <option value="legitimate">Легитимные</option>
            </select>
            <select aria-label="Уровень риска" className={selectClass} value={query.risk_level ?? ''}
              onChange={(e) => setFilter({ risk_level: e.target.value as RiskLevel | '' })}>
              <option value="">Любой риск</option>
              <option value="high">Высокий</option>
              <option value="medium">Средний</option>
              <option value="low">Низкий</option>
            </select>
            <Button type="submit">Найти</Button>
          </form>

          {message && <p role="status" className="mb-3 text-sm text-muted">{message}</p>}
          {error && <ErrorState error={error} onRetry={reload} />}
          {loading && !data && <Loading />}
          {data && data.items.length === 0 && (
            <EmptyState title="Записей нет">
              {query.search || query.verdict || query.risk_level
                ? 'Измените условия поиска.'
                : <>Проверьте сообщение на странице <Link className="text-signal underline" to="/analyze">анализа</Link>, и результат появится здесь.</>}
            </EmptyState>
          )}
          {data && data.items.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-muted">
                  <tr className="border-b border-line">
                    <th className="py-2 pr-3 font-medium">Дата</th>
                    <th className="py-2 pr-3 font-medium">Результат</th>
                    <th className="py-2 pr-3 font-medium">Риск</th>
                    <th className="py-2 pr-3 text-right font-medium">Вероятность</th>
                    <th className="py-2 pr-3 font-medium">Сообщение</th>
                    <th className="py-2 font-medium"><span className="sr-only">Действия</span></th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((item) => (
                    <tr key={item.id} className="border-b border-line last:border-0">
                      <td className="whitespace-nowrap py-2.5 pr-3 text-muted">{dateTime(item.created_at)}</td>
                      <td className="py-2.5 pr-3 font-medium">{VERDICT_LABEL[item.verdict]}</td>
                      <td className="py-2.5 pr-3"><RiskBadge level={item.risk_level} /></td>
                      <td className="py-2.5 pr-3 text-right">{formatProbability(item.phishing_probability)}</td>
                      <td className="max-w-xs py-2.5 pr-3">
                        <span className="line-clamp-1">
                          {item.preview ?? <span className="text-muted">текст не сохранён, {integer(item.message_length)} симв.</span>}
                        </span>
                        <span className="text-xs text-muted">индикаторов: {item.indicator_ids.length}</span>
                      </td>
                      <td className="whitespace-nowrap py-2.5 text-right">
                        <Link to={`/history/${item.id}`} className="inline-flex rounded-md p-2 text-muted hover:bg-sunken hover:text-ink" aria-label={`Открыть запись №${item.id}`}>
                          <Eye className="size-4" />
                        </Link>
                        <button type="button" onClick={() => remove(item.id)} className="rounded-md p-2 text-muted hover:bg-high-soft hover:text-high" aria-label={`Удалить запись №${item.id}`}>
                          <Trash2 className="size-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {data && data.total > 0 && (
            <nav aria-label="Страницы" className="mt-4 flex items-center justify-between gap-3 text-sm">
              <span className="text-muted">Всего: {integer(data.total)}</span>
              <span className="flex items-center gap-2">
                <Button variant="ghost" aria-label="Предыдущая страница" disabled={data.page <= 1}
                  onClick={() => setQuery((q) => ({ ...q, page: (q.page ?? 1) - 1 }))}>
                  <ChevronLeft className="size-4" />
                </Button>
                {data.page} из {pages}
                <Button variant="ghost" aria-label="Следующая страница" disabled={data.page >= pages}
                  onClick={() => setQuery((q) => ({ ...q, page: (q.page ?? 1) + 1 }))}>
                  <ChevronRight className="size-4" />
                </Button>
              </span>
            </nav>
          )}
        </Panel>
        <div className="space-y-6">
          <SettingsPanel />
          <Panel title="Удаление данных" description="Все сохранённые результаты и тексты будут удалены без возможности восстановления.">
            <Button variant="danger" onClick={clearAll} disabled={!data || data.total === 0}>
              <Trash2 className="size-4" aria-hidden />
              Очистить историю
            </Button>
          </Panel>
        </div>
      </div>
    </>
  )
}
