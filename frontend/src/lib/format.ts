import type { RiskLevel, Verdict } from '../api/types'

export const RISK_LABEL: Record<RiskLevel, string> = {
  low: 'Низкий риск',
  medium: 'Средний риск',
  high: 'Высокий риск',
}

export const VERDICT_LABEL: Record<Verdict, string> = {
  phishing: 'Фишинг',
  legitimate: 'Легитимное',
}

export const SEVERITY_LABEL: Record<RiskLevel, string> = {
  low: 'низкая важность',
  medium: 'средняя важность',
  high: 'высокая важность',
}

export const LANGUAGE_LABEL: Record<string, string> = {
  en: 'английский',
  ru: 'русский',
  mixed: 'смешанный',
  unknown: 'не определён',
}

const percentFormat = new Intl.NumberFormat('ru-RU', {
  style: 'percent',
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
})
const numberFormat = new Intl.NumberFormat('ru-RU')
const dateTimeFormat = new Intl.DateTimeFormat('ru-RU', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export const percent = (value: number) => percentFormat.format(value)
/** Model probability: never shown as a certain 0 % or 100 % after rounding. */
export const formatProbability = (value: number) =>
  value >= 0.999 ? `> ${percent(0.999)}` : value < 0.001 ? `< ${percent(0.001)}` : percent(value)
export const integer = (value: number) => numberFormat.format(value)
export const decimal = (value: number, digits = 3) =>
  value.toLocaleString('ru-RU', { minimumFractionDigits: digits, maximumFractionDigits: digits })
export const dateTime = (iso: string) => dateTimeFormat.format(new Date(iso))
export const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })
