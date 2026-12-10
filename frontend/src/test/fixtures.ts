import type { AnalysisResponse } from '../api/types'

export const SAMPLE: AnalysisResponse = {
  id: 1,
  created_at: '2026-12-10T10:00:00Z',
  verdict: 'phishing',
  is_phishing: true,
  phishing_probability: 0.93,
  risk_level: 'high',
  thresholds: { low: 0.1, decision: 0.4, high: 0.8 },
  explanation: {
    summary: 'Модель классифицирует сообщение как фишинговым.',
    model_factors_phishing: [
      { feature: 'word:verify', label: 'verify', block: 'word', contribution: 1.2, spans: [{ start: 0, end: 6 }] },
    ],
    model_factors_legitimate: [],
    contribution_totals: { intercept: -1, word: 2 },
  },
  indicators: [
    {
      id: 'url_present', category: 'url', severity: 'low', title: 'Сообщение содержит ссылку',
      description: 'В тексте есть ссылка.', matches: [{ start: 12, end: 30, text: 'http://x.example/a' }],
    },
  ],
  recommendations: ['Не переходите по ссылкам.'],
  analyzed_text: 'Verify now: http://x.example/a <b>bold</b>',
  language: 'en',
  model_applicable: true,
  warnings: [],
  truncated: false,
  model_version: '1.0.0',
  processing_time_ms: 12.5,
  text_stored: false,
}
