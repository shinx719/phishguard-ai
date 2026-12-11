import { Download, Eraser, FileSpreadsheet, LoaderCircle, ScanSearch, Upload } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api/client'
import type { AnalysisResponse, BatchResponse } from '../api/types'
import { AnalysisResultView } from '../components/AnalysisResultView'
import { RiskBadge } from '../components/RiskBadge'
import { Button, EmptyState, ErrorState, PageHeader, Panel } from '../components/ui'
import { DEMO_MESSAGES } from '../data/demoMessages'
import { downloadCsv, toCsv } from '../lib/csv'
import { LANGUAGE_LABEL, VERDICT_LABEL, integer, formatProbability } from '../lib/format'
import { useAsync } from '../lib/useAsync'

export const MAX_CHARS = 10_000

function SingleMessage({ onResult }: { onResult: (r: AnalysisResponse | null, e: Error | null) => void }) {
  const [text, setText] = useState('')
  const [save, setSave] = useState(true)
  const [storeText, setStoreText] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.settings().then((s) => {
      setSave(s.history_enabled)
      setStoreText(s.store_text_by_default)
    }).catch(() => undefined)
  }, [])

  const tooLong = text.length > MAX_CHARS
  const canSubmit = text.trim().length > 0 && !tooLong && !busy

  async function submit(event?: FormEvent) {
    event?.preventDefault()
    if (!canSubmit) return
    setBusy(true)
    try {
      onResult(await api.analyze(text, save, save && storeText), null)
    } catch (error) {
      onResult(null, error as Error)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div>
        <label htmlFor="message" className="mb-1.5 block text-sm font-medium">
          Текст сообщения
        </label>
        <textarea
          id="message"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submit()
          }}
          rows={12}
          placeholder="Вставьте текст письма, SMS или сообщения из мессенджера"
          aria-describedby="message-counter"
          aria-invalid={tooLong}
          className="w-full resize-y rounded-lg border border-line bg-surface px-3 py-2.5 font-serif leading-7 placeholder:font-sans placeholder:text-muted focus:border-signal focus:outline-none"
        />
        <p id="message-counter" className={`mt-1 text-right text-xs ${tooLong ? 'text-high' : 'text-muted'}`}>
          {integer(text.length)} / {integer(MAX_CHARS)} символов
          {tooLong && ' — сократите текст'}
        </p>
      </div>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">Примеры для демонстрации</legend>
        <div className="flex flex-wrap gap-2">
          {DEMO_MESSAGES.map((demo) => (
            <button
              key={demo.id}
              type="button"
              onClick={() => setText(demo.text)}
              className="rounded-md border border-line px-2.5 py-1.5 text-left text-xs hover:bg-sunken"
            >
              <span className="block font-medium">{demo.title}</span>
              <span className="text-muted">{demo.kind}</span>
            </button>
          ))}
        </div>
      </fieldset>

      <div className="space-y-2 text-sm">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} className="size-4 accent-[var(--signal)]" />
          Сохранить результат в историю
        </label>
        <label className={`flex items-center gap-2 ${save ? '' : 'opacity-50'}`}>
          <input
            type="checkbox"
            checked={save && storeText}
            disabled={!save}
            onChange={(e) => setStoreText(e.target.checked)}
            className="size-4 accent-[var(--signal)]"
          />
          Сохранить и сам текст (по умолчанию хранится только результат)
        </label>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" disabled={!canSubmit}>
          {busy ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : <ScanSearch className="size-4" aria-hidden />}
          {busy ? 'Анализ…' : 'Проверить сообщение'}
        </Button>
        <Button
          variant="ghost"
          onClick={() => {
            setText('')
            onResult(null, null)
          }}
          disabled={busy || (!text && true)}
        >
          <Eraser className="size-4" aria-hidden />
          Очистить
        </Button>
      </div>
      <p className="text-xs text-muted">Ctrl + Enter — проверить. Текст не передаётся сторонним сервисам.</p>
    </form>
  )
}

function BatchUpload({ onResult }: { onResult: (r: BatchResponse | null, e: Error | null) => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!file) return
    setBusy(true)
    try {
      onResult(await api.analyzeBatch(file), null)
    } catch (error) {
      onResult(null, error as Error)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="text-sm text-muted">
        CSV в кодировке UTF-8: колонка <code>text</code> или текст в первой колонке. До 500 строк и
        1 МБ. Результаты пакетной проверки не сохраняются в историю.
      </p>
      <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border border-dashed border-line px-4 py-8 text-center text-sm hover:bg-sunken">
        <FileSpreadsheet className="size-6 text-muted" aria-hidden />
        {file ? file.name : 'Выберите CSV-файл'}
        <input
          type="file"
          accept=".csv,text/csv"
          className="sr-only"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
      <Button type="submit" variant="primary" disabled={!file || busy}>
        {busy ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : <Upload className="size-4" aria-hidden />}
        {busy ? 'Анализ…' : 'Проверить файл'}
      </Button>
    </form>
  )
}

function BatchResults({ result }: { result: BatchResponse }) {
  function exportCsv() {
    const rows = result.items.map((i) => [
      i.row,
      i.text_preview,
      i.verdict ? VERDICT_LABEL[i.verdict] : '',
      i.phishing_probability ?? '',
      i.risk_level ?? '',
      i.indicator_ids.join(' '),
      i.error ?? '',
    ])
    downloadCsv(
      'phishguard-batch-results.csv',
      toCsv(['row', 'text_preview', 'verdict', 'phishing_probability', 'risk_level', 'indicators', 'error'], rows),
    )
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm">
          Проверено {integer(result.analyzed)} из {integer(result.total)}, фишинг:{' '}
          <strong>{integer(result.phishing)}</strong>
          {result.failed > 0 && `, с ошибками: ${integer(result.failed)}`}
        </p>
        <Button onClick={exportCsv}>
          <Download className="size-4" aria-hidden />
          Скачать результаты CSV
        </Button>
      </div>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full text-sm">
          <thead className="bg-sunken text-left text-xs text-muted">
            <tr>
              <th className="px-3 py-2 font-medium">Строка</th>
              <th className="px-3 py-2 font-medium">Текст</th>
              <th className="px-3 py-2 font-medium">Результат</th>
              <th className="px-3 py-2 text-right font-medium">Вероятность</th>
            </tr>
          </thead>
          <tbody>
            {result.items.map((item) => (
              <tr key={item.row} className="border-t border-line">
                <td className="px-3 py-2 text-muted">{item.row}</td>
                <td className="max-w-xs truncate px-3 py-2">{item.text_preview || '—'}</td>
                <td className="px-3 py-2">
                  {item.error ? <span className="text-high">{item.error}</span> : item.risk_level && <RiskBadge level={item.risk_level} />}
                </td>
                <td className="px-3 py-2 text-right">
                  {item.phishing_probability !== null ? formatProbability(item.phishing_probability) : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function AnalyzePage() {
  const [mode, setMode] = useState<'single' | 'batch'>('single')
  const [result, setResult] = useState<AnalysisResponse | null>(null)
  const [batch, setBatch] = useState<BatchResponse | null>(null)
  const [error, setError] = useState<Error | null>(null)

  const tab = (value: typeof mode, label: string) => (
    <button
      type="button"
      role="tab"
      aria-selected={mode === value}
      onClick={() => {
        setMode(value)
        setError(null)
      }}
      className={`rounded-md px-3 py-1.5 text-sm ${mode === value ? 'bg-surface font-medium shadow-sm' : 'text-muted hover:text-ink'}`}
    >
      {label}
    </button>
  )

  const languages = useAsync(() => api.modelInfo(), []).data?.dataset?.languages
  return (
    <>
      <PageHeader title="Анализ сообщения">
        Модель оценит вероятность фишинга и покажет, какие слова и признаки повлияли на решение.
        {languages && (
          <span className="mt-1 block text-sm">
            Поддерживаемые языки: {languages.map((l) => LANGUAGE_LABEL[l] ?? l).join(', ')}
            {languages.includes('ru') && ' (русский — экспериментально: модель обучена на машинном переводе)'}.
          </span>
        )}
      </PageHeader>
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Panel>
          <div role="tablist" className="mb-4 inline-flex gap-1 rounded-lg bg-sunken p-1">
            {tab('single', 'Одно сообщение')}
            {tab('batch', 'CSV-файл')}
          </div>
          {mode === 'single' ? (
            <SingleMessage
              onResult={(r, e) => {
                setResult(r)
                setError(e)
              }}
            />
          ) : (
            <BatchUpload
              onResult={(r, e) => {
                setBatch(r)
                setError(e)
              }}
            />
          )}
        </Panel>
        <Panel className="min-h-[24rem]">
          {error && <ErrorState error={error} />}
          {!error && mode === 'single' && (result ? <AnalysisResultView result={result} /> : (
            <EmptyState title="Здесь появится результат">
              Вставьте текст или выберите пример и нажмите «Проверить сообщение».
            </EmptyState>
          ))}
          {!error && mode === 'batch' && (batch ? <BatchResults result={batch} /> : (
            <EmptyState title="Результаты пакетной проверки">Загрузите CSV-файл с сообщениями.</EmptyState>
          ))}
        </Panel>
      </div>
    </>
  )
}
