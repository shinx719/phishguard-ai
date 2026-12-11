import { api } from '../api/client'
import type { BilingualSummary, BinaryMetrics, EvalSet, GroupMetric, LanguageEvalResult } from '../api/types'
import { MetricBars } from '../components/charts'
import { ErrorState, Loading, PageHeader, Panel, Stat } from '../components/ui'
import { dateTime, decimal, integer, percent } from '../lib/format'
import { useAsync } from '../lib/useAsync'

const SOURCE_NAMES: Record<string, string> = {
  nazario: 'Nazario (фишинговые письма)',
  nigerian_fraud: 'Nigerian Fraud (мошеннические письма)',
  nazario_5_legit: 'Nazario_5 (легитимные письма)',
  nigerian_5_legit: 'Nigerian_5 (легитимные письма)',
  spamassassin_ham: 'SpamAssassin (легитимные письма)',
  enron_ham: 'Enron (легитимные письма)',
  sms_smishing: 'SMS: легитимные и smishing',
}

function ConfusionMatrix({ m }: { m: BinaryMetrics }) {
  const cm = m.confusion_matrix
  const cell = (value: number, total: number, correct: boolean, label: string) => (
    <div className={`rounded-lg p-3 ${correct ? 'bg-low-soft' : 'bg-high-soft'}`}>
      <p className="text-xs text-muted">{label}</p>
      <p className="text-xl font-semibold">{integer(value)}</p>
      <p className="text-xs text-muted">{percent(value / total)} строки</p>
    </div>
  )
  const legit = cm.tn + cm.fp
  const phish = cm.fn + cm.tp
  return (
    <div className="grid grid-cols-[auto_1fr_1fr] gap-2 text-sm">
      <span />
      <span className="text-center text-xs text-muted">Предсказано: легитимное</span>
      <span className="text-center text-xs text-muted">Предсказано: фишинг</span>
      <span className="self-center text-xs text-muted">Факт: легитимное</span>
      {cell(cm.tn, legit, true, 'Верно (TN)')}
      {cell(cm.fp, legit, false, 'Ложная тревога (FP)')}
      <span className="self-center text-xs text-muted">Факт: фишинг</span>
      {cell(cm.fn, phish, false, 'Пропуск (FN)')}
      {cell(cm.tp, phish, true, 'Верно (TP)')}
    </div>
  )
}

function GroupTable({ groups }: { groups: Record<string, GroupMetric> }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-muted">
          <tr className="border-b border-line">
            <th className="py-2 pr-3 font-medium">Источник</th>
            <th className="py-2 pr-3 text-right font-medium">Сообщений</th>
            <th className="py-2 pr-3 text-right font-medium">Полнота</th>
            <th className="py-2 text-right font-medium">Ложные срабатывания</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(groups).map(([key, g]) => (
            <tr key={key} className="border-b border-line last:border-0">
              <td className="py-2 pr-3">{SOURCE_NAMES[key] ?? key}</td>
              <td className="py-2 pr-3 text-right">{integer(g.n)}</td>
              <td className="py-2 pr-3 text-right">{g.recall !== null ? percent(g.recall) : '—'}</td>
              <td className="py-2 text-right">{g.false_positive_rate !== null ? percent(g.false_positive_rate) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const EVAL_SETS: { key: EvalSet; title: string; note: string }[] = [
  { key: 'en_test', title: 'Английский, тестовая выборка', note: 'реальные письма и SMS' },
  { key: 'ru_test', title: 'Русский, тестовая выборка', note: 'машинный перевод тех же корпусов' },
  { key: 'ru_live', title: 'Русский, реальные легитимные', note: 'открытый Telegram-чат, только легитимные' },
  { key: 'ru_unk', title: 'Русский, чат магазина', note: 'происхождение не подтверждено, только легитимные' },
  { key: 'ru_spam', title: 'Русский спам (диагностика)', note: 'реклама и «работа на дому», не фишинг' },
]

const cellValue = (r: LanguageEvalResult | undefined, metric: 'f1' | 'recall' | 'fpr') => {
  if (!r) return '—'
  if (metric === 'fpr') {
    const value = r.false_positive_rate ?? r.flagged_as_phishing
    return value === undefined ? '—' : percent(value)
  }
  const value = r[metric]
  return value === undefined ? '—' : decimal(value)
}

function LanguageQuality({ summary }: { summary: BilingualSummary }) {
  const results = summary.final.results
  const paired = summary.final.paired_test_agreement
  return (
    <Panel title="Качество по языкам"
      description="Итоговая модель после калибровки. Для наборов, где есть только легитимные сообщения, вместо F1 указана доля ложных срабатываний. Для спама это доля сообщений, ошибочно отнесённых к фишингу.">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-muted">
            <tr className="border-b border-line">
              <th className="py-2 pr-3 font-medium">Набор</th>
              <th className="py-2 pr-3 text-right font-medium">F1</th>
              <th className="py-2 pr-3 text-right font-medium">Полнота</th>
              <th className="py-2 text-right font-medium">Ложные срабатывания</th>
            </tr>
          </thead>
          <tbody>
            {EVAL_SETS.filter((s) => results[s.key]).map((s) => (
              <tr key={s.key} className="border-b border-line last:border-0">
                <td className="py-2 pr-3">{s.title}<span className="block text-xs text-muted">{s.note}</span></td>
                <td className="py-2 pr-3 text-right">{cellValue(results[s.key], 'f1')}</td>
                <td className="py-2 pr-3 text-right">{cellValue(results[s.key], 'recall')}</td>
                <td className="py-2 text-right">{cellValue(results[s.key], 'fpr')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-4 text-sm text-muted">
        Полнота на реальном русском фишинге не измерена: открытых наборов таких сообщений с подтверждённой
        лицензией нет (см. docs/DATA_SOURCES.md).
        {paired && ` Одно и то же сообщение в оригинале и в переводе получает одинаковый класс в ${percent(paired.same_class)} случаев (${integer(paired.n)} пар из тестовой выборки).`}
      </p>
    </Panel>
  )
}

function ExperimentsTable({ summary }: { summary: BilingualSummary }) {
  return (
    <Panel title="Эксперименты EXP-01…EXP-05"
      description="Все модели оценены на одних и тех же наборах. Модель выбиралась по F1 на валидационных выборках EN и RU; тестовые и реальные русские наборы в выборе не участвовали.">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-muted">
            <tr className="border-b border-line">
              <th className="py-2 pr-3 font-medium">Эксперимент</th>
              <th className="py-2 pr-3 text-right font-medium">F1, EN</th>
              <th className="py-2 pr-3 text-right font-medium">F1, RU (перевод)</th>
              <th className="py-2 text-right font-medium">Ложные срабатывания, реальный RU</th>
            </tr>
          </thead>
          <tbody>
            {summary.experiments.map((e) => (
              <tr key={e.key} className="border-b border-line last:border-0">
                <td className="py-2 pr-3">{e.title}</td>
                <td className="py-2 pr-3 text-right">{cellValue(e.results.en_test, 'f1')}</td>
                <td className="py-2 pr-3 text-right">{cellValue(e.results.ru_test, 'f1')}</td>
                <td className="py-2 text-right">{cellValue(e.results.ru_live, 'fpr')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}

export function ModelPage() {
  const info = useAsync(() => api.modelInfo(), [])
  const metrics = useAsync(() => api.modelMetrics(), [])
  const error = info.error ?? metrics.error
  if (error) return <><PageHeader title="Модель искусственного интеллекта" /><ErrorState error={error} onRetry={() => { info.reload(); metrics.reload() }} /></>
  if (!info.data || !metrics.data) return <><PageHeader title="Модель искусственного интеллекта" /><Loading /></>

  const card = info.data
  const final = metrics.data.final_model
  const test = final.test_calibrated
  const bilingual = card.dataset.languages.includes('ru') ? metrics.data.bilingual : null
  const deployed = card.metrics_test
  const latency = bilingual?.final.latency_ms_per_message ?? final.end_to_end_ms_per_message
  const rows = Object.entries(metrics.data.comparison)
  const chartData = rows.map(([, m]) => ({
    model: m.title.replace(' (LinearSVC)', '').replace('Naive Bayes', 'NB'),
    f1: m.test.f1, precision: m.test.precision, recall: m.test.recall, pr_auc: m.test.pr_auc,
  }))

  return (
    <>
      <PageHeader title="Модель искусственного интеллекта">
        Все значения загружаются из результатов эксперимента{' '}
        <code className="text-sm">scripts/train.py</code> от {dateTime(metrics.data.generated_at)}
        {bilingual && <> и <code className="text-sm">scripts/experiments_ru.py</code> от {dateTime(bilingual.generated_at)}</>}.
      </PageHeader>
      <div className="space-y-6">
        <Panel title={`${card.algorithm}, версия ${card.model_version}`}
          description={`Признаки: TF-IDF слов и биграмм + символьные n-граммы (${integer(card.n_features)} признаков). Вероятность откалибрована методом Платта на валидационной выборке.`}>
          <dl className="grid grid-cols-2 gap-6 md:grid-cols-3 xl:grid-cols-6">
            <Stat label={bilingual ? 'F1, английский' : 'F1 (тест)'} value={decimal(deployed.f1)} />
            {bilingual ? (
              <>
                <Stat label="F1, русский (перевод)" value={cellValue(bilingual.final.results.ru_test, 'f1')} />
                <Stat label="Ложные срабатывания, реальный RU" value={cellValue(bilingual.final.results.ru_live, 'fpr')} />
              </>
            ) : (
              <>
                <Stat label="Precision" value={decimal(deployed.precision)} />
                <Stat label="Recall" value={decimal(deployed.recall)} />
              </>
            )}
            <Stat label="ROC-AUC, EN" value={decimal(deployed.roc_auc, 4)} />
            <Stat label="PR-AUC, EN" value={decimal(deployed.pr_auc, 4)} />
            <Stat label="Время на сообщение" value={`${decimal(latency, 1)} мс`} />
          </dl>
          <p className="mt-4 text-sm text-muted">
            Обучающая выборка: {integer(card.dataset.train)} сообщений, валидационная —{' '}
            {integer(card.dataset.val)}, тестовая — {integer(card.dataset.test)}. Порог классификации{' '}
            {percent(card.thresholds.decision)}; зоны риска: низкий &lt; {percent(card.thresholds.low)}, высокий ≥{' '}
            {percent(card.thresholds.high)}. Итоговая модель выбрана по максимальному F1 на валидационной выборке
            (при равенстве — по полноте); тестовая выборка в выборе не участвовала.
            {bilingual && ` Языки: английский и русский. Русская часть обучена на машинном переводе английских корпусов.`}
          </p>
        </Panel>

        {bilingual && (
          <>
            <LanguageQuality summary={bilingual} />
            <ExperimentsTable summary={bilingual} />
            <div className="pt-4">
              <h2 className="text-lg font-semibold">Базовое исследование: англоязычная модель v1.0</h2>
              <p className="mt-1 text-sm text-muted">
                Ниже приведены результаты <code>scripts/train.py</code>: сравнение пяти алгоритмов, абляция и анализ
                по источникам. На них основан выбор признаков и алгоритма двуязычной модели.
              </p>
            </div>
          </>
        )}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Panel title="Матрица ошибок" description={bilingual ? 'Англоязычная модель v1.0 на тестовой выборке, после калибровки.' : 'Итоговая модель на тестовой выборке, после калибровки.'}>
            <ConfusionMatrix m={test} />
          </Panel>
          <Panel title="Распределение уровней риска" description="Сколько сообщений тестовой выборки попало в каждую зону.">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted">
                <tr className="border-b border-line">
                  <th className="py-2 font-medium">Уровень</th>
                  <th className="py-2 text-right font-medium">Легитимные</th>
                  <th className="py-2 text-right font-medium">Фишинговые</th>
                </tr>
              </thead>
              <tbody>
                {(['low', 'medium', 'high'] as const).map((level) => (
                  <tr key={level} className="border-b border-line last:border-0">
                    <td className="py-2">{{ low: 'Низкий', medium: 'Средний', high: 'Высокий' }[level]}</td>
                    <td className="py-2 text-right">{integer(final.test_risk_distribution[level].legitimate)}</td>
                    <td className="py-2 text-right">{integer(final.test_risk_distribution[level].phishing)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </div>

        <Panel title="Сравнение моделей" description="Метрики на тестовой выборке при стандартном правиле решения. Модель выбиралась только по валидационной выборке.">
          <MetricBars data={chartData} metrics={[
            { key: 'f1', name: 'F1' }, { key: 'precision', name: 'Precision' },
            { key: 'recall', name: 'Recall' }, { key: 'pr_auc', name: 'PR-AUC' },
          ]} />
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted">
                <tr className="border-b border-line">
                  <th className="py-2 pr-3 font-medium">Модель</th>
                  <th className="py-2 pr-3 font-medium">Параметры</th>
                  <th className="py-2 pr-3 text-right font-medium">F1 (CV)</th>
                  <th className="py-2 pr-3 text-right font-medium">F1 (валид.)</th>
                  <th className="py-2 pr-3 text-right font-medium">F1 (тест)</th>
                  <th className="py-2 pr-3 text-right font-medium">ROC-AUC</th>
                  <th className="py-2 pr-3 text-right font-medium">Обучение, с</th>
                  <th className="py-2 text-right font-medium">мс / сообщ.</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(([key, m]) => (
                  <tr key={key} className={`border-b border-line last:border-0 ${key === final.model_key ? 'font-medium' : ''}`}>
                    <td className="py-2 pr-3">{m.title}{key === final.model_key && ' — выбрана'}</td>
                    <td className="py-2 pr-3 text-muted">{Object.entries(m.params).map(([k, v]) => `${k}=${+v.toFixed(4)}`).join(', ')}</td>
                    <td className="py-2 pr-3 text-right">{decimal(m.cv.f1_mean)} ± {decimal(m.cv.f1_std)}</td>
                    <td className="py-2 pr-3 text-right">{decimal(m.val.f1)}</td>
                    <td className="py-2 pr-3 text-right">{decimal(m.test.f1)}</td>
                    <td className="py-2 pr-3 text-right">{decimal(m.test.roc_auc, 4)}</td>
                    <td className="py-2 pr-3 text-right">{decimal(m.classifier_train_seconds, 1)}</td>
                    <td className="py-2 text-right">{decimal(m.predict_ms_per_message, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Panel title="Качество по источникам данных" description="Тестовая выборка: полнота для фишинговых источников, доля ложных срабатываний — для легитимных.">
            <GroupTable groups={final.test_by_source} />
          </Panel>
          <Panel title="Абляция предобработки" description="F1 логистической регрессии на валидационной выборке при разных вариантах признаков.">
            <ul className="space-y-2 text-sm">
              {metrics.data.ablation.map((row) => (
                <li key={row.name} className="flex justify-between gap-3 border-b border-line pb-2 last:border-0">
                  <span>{row.name}</span>
                  <span className="text-muted">{decimal(row.val.f1, 4)}</span>
                </li>
              ))}
            </ul>
          </Panel>
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Panel title="Источники данных">
            <ul className="space-y-2 text-sm">
              {Object.entries(card.dataset_statistics?.by_source_label ?? {}).map(([key, labels]) => (
                <li key={key} className="flex justify-between gap-3">
                  <span>{SOURCE_NAMES[key] ?? key}</span>
                  <span className="text-muted">
                    {labels['1'] ? `фишинг: ${integer(labels['1'])}` : ''}
                    {labels['1'] && labels['0'] ? ', ' : ''}
                    {labels['0'] ? `легит.: ${integer(labels['0'])}` : ''}
                  </span>
                </li>
              ))}
            </ul>
          </Panel>
          <Panel title="Ограничения системы">
            <ul className="list-disc space-y-2 pl-5 text-sm">
              {card.limitations.map((item) => <li key={item}>{item}</li>)}
            </ul>
          </Panel>
        </div>
      </div>
    </>
  )
}
