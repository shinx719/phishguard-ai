import { AlertTriangle, Brain, Clock, Cpu, Languages, ListChecks, Microscope } from 'lucide-react'
import { useMemo, useState } from 'react'
import type { AnalysisResponse, Indicator, ModelFactor } from '../api/types'
import { LANGUAGE_LABEL, SEVERITY_LABEL, VERDICT_LABEL, decimal } from '../lib/format'
import type { Annotation } from '../lib/highlight'
import { HighlightedText } from './HighlightedText'
import { RiskBadge } from './RiskBadge'
import { RiskScale } from './RiskScale'

const SEVERITY_DOT = { high: 'bg-high', medium: 'bg-medium', low: 'bg-muted' }

function FactorList({
  factors,
  direction,
  activeKey,
  onSelect,
}: {
  factors: ModelFactor[]
  direction: 'phishing' | 'legitimate'
  activeKey: string | null
  onSelect: (key: string) => void
}) {
  if (factors.length === 0) return <p className="text-sm text-muted">Нет признаков.</p>
  const max = Math.max(...factors.map((f) => Math.abs(f.contribution)))
  return (
    <ul className="space-y-1">
      {factors.map((factor) => {
        const key = `f:${factor.feature}`
        const width = `${(Math.abs(factor.contribution) / max) * 100}%`
        return (
          <li key={factor.feature}>
            <button
              type="button"
              onClick={() => onSelect(key)}
              aria-pressed={activeKey === key}
              disabled={factor.spans.length === 0}
              className={`grid w-full grid-cols-[minmax(0,1fr)_5rem_3.5rem] items-center gap-3 rounded-md px-2 py-1 text-left text-sm hover:bg-sunken disabled:cursor-default disabled:hover:bg-transparent ${activeKey === key ? 'bg-signal-soft' : ''}`}
            >
              <span className="truncate">{factor.label}</span>
              <span className="h-1.5 rounded-full bg-sunken">
                <span
                  className={`block h-1.5 rounded-full ${direction === 'phishing' ? 'bg-high' : 'bg-low'}`}
                  style={{ width }}
                />
              </span>
              <span className="text-right text-xs text-muted">
                {factor.contribution > 0 ? '+' : '−'}
                {decimal(Math.abs(factor.contribution), 2)}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

function IndicatorList({
  indicators,
  activeKey,
  onSelect,
}: {
  indicators: Indicator[]
  activeKey: string | null
  onSelect: (key: string) => void
}) {
  if (indicators.length === 0)
    return <p className="text-sm text-muted">Подозрительных индикаторов не обнаружено.</p>
  return (
    <ul className="space-y-2">
      {indicators.map((indicator) => {
        const key = `i:${indicator.id}`
        const active = activeKey === key
        return (
          <li key={indicator.id}>
            <button
              type="button"
              onClick={() => onSelect(key)}
              aria-pressed={active}
              aria-expanded={active}
              className={`w-full rounded-lg border px-3 py-2 text-left text-sm transition ${active ? 'border-ink/40 bg-sunken' : 'border-line hover:bg-sunken'}`}
            >
              <span className="flex items-center gap-2 font-medium">
                <span className={`size-2 shrink-0 rounded-full ${SEVERITY_DOT[indicator.severity]}`} aria-hidden />
                {indicator.title}
                <span className="ml-auto text-xs font-normal text-muted">
                  {SEVERITY_LABEL[indicator.severity]}
                  {indicator.matches.length > 1 && `, совпадений: ${indicator.matches.length}`}
                </span>
              </span>
              {active && <span className="mt-1.5 block text-muted">{indicator.description}</span>}
            </button>
          </li>
        )
      })}
    </ul>
  )
}

export function AnalysisResultView({ result }: { result: AnalysisResponse }) {
  const [activeKey, setActiveKey] = useState<string | null>(null)
  const toggle = (key: string) => setActiveKey((current) => (current === key ? null : key))

  const annotations = useMemo<Annotation[]>(() => {
    const list: Annotation[] = []
    for (const indicator of result.indicators) {
      for (const m of indicator.matches) {
        list.push({ key: `i:${indicator.id}`, start: m.start, end: m.end, tone: indicator.severity, title: indicator.title })
      }
    }
    for (const factor of result.explanation.model_factors_phishing) {
      for (const s of factor.spans) {
        list.push({
          key: `f:${factor.feature}`,
          start: s.start,
          end: s.end,
          tone: 'model',
          title: `Признак модели «${factor.label}»: +${decimal(factor.contribution, 2)}`,
        })
      }
    }
    return list
  }, [result])

  const isPhishing = result.verdict === 'phishing'
  return (
    <article className="space-y-6" aria-live="polite">
      <header className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className={`text-3xl font-semibold tracking-tight ${isPhishing ? 'text-high' : 'text-ink'}`}>
            {VERDICT_LABEL[result.verdict]}
          </h2>
          <RiskBadge level={result.risk_level} size="lg" />
        </div>
        <RiskScale probability={result.phishing_probability} thresholds={result.thresholds} />
        <dl className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
          <div className="flex items-center gap-1">
            <Clock className="size-3.5" aria-hidden />
            <dt className="sr-only">Время анализа</dt>
            <dd>{decimal(result.processing_time_ms, 1)} мс</dd>
          </div>
          <div className="flex items-center gap-1">
            <Cpu className="size-3.5" aria-hidden />
            <dt>Модель</dt>
            <dd>v{result.model_version}</dd>
          </div>
          <div className="flex items-center gap-1">
            <Languages className="size-3.5" aria-hidden />
            <dt>Язык</dt>
            <dd>{LANGUAGE_LABEL[result.language] ?? result.language}</dd>
          </div>
        </dl>
      </header>

      {result.warnings.length > 0 && (
        <div className="space-y-1 rounded-lg border border-medium/40 bg-medium-soft px-4 py-3 text-sm">
          {result.warnings.map((warning) => (
            <p key={warning} className="flex gap-2">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-medium" aria-hidden />
              {warning}
            </p>
          ))}
        </div>
      )}

      <p className="max-w-prose leading-relaxed">{result.explanation.summary}</p>

      <section>
        <h3 className="mb-2 font-semibold">Сообщение с пометками</h3>
        {result.analyzed_text ? (
          <>
            <HighlightedText
              text={result.analyzed_text}
              annotations={annotations}
              activeKey={activeKey}
              onSelect={toggle}
            />
            <p className="mt-2 text-xs text-muted">
              Синим подчёркнуты слова, повысившие оценку модели; красным и жёлтым — эвристические
              индикаторы. Нажмите на пометку или пункт списка, чтобы увидеть пояснение. Ссылки
              показаны как текст и не открываются.
            </p>
          </>
        ) : (
          <p className="text-sm text-muted">Текст сообщения не сохранялся — пометки недоступны.</p>
        )}
      </section>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section>
          <h3 className="mb-1 flex items-center gap-2 font-semibold">
            <Brain className="size-4 text-signal" aria-hidden />
            Решение модели
          </h3>
          <p className="mb-3 text-xs text-muted">
            Вклад признака = вес TF-IDF в тексте × коэффициент модели. Положительный вклад
            приближает к «фишингу», отрицательный — к «легитимному».
          </p>
          <h4 className="mb-1 text-sm text-muted">За фишинг</h4>
          <FactorList factors={result.explanation.model_factors_phishing} direction="phishing" activeKey={activeKey} onSelect={toggle} />
          <h4 className="mb-1 mt-4 text-sm text-muted">За легитимность</h4>
          <FactorList factors={result.explanation.model_factors_legitimate} direction="legitimate" activeKey={activeKey} onSelect={toggle} />
        </section>
        <section>
          <h3 className="mb-1 flex items-center gap-2 font-semibold">
            <Microscope className="size-4 text-signal" aria-hidden />
            Эвристические индикаторы
          </h3>
          <p className="mb-3 text-xs text-muted">
            Проверяются правилами отдельно от модели и не меняют её оценку. Один индикатор сам
            по себе не означает фишинг.
          </p>
          <IndicatorList indicators={result.indicators} activeKey={activeKey} onSelect={toggle} />
        </section>
      </div>

      <section>
        <h3 className="mb-2 flex items-center gap-2 font-semibold">
          <ListChecks className="size-4 text-signal" aria-hidden />
          Рекомендации
        </h3>
        <ul className="list-disc space-y-1 pl-5 text-sm">
          {result.recommendations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
    </article>
  )
}
