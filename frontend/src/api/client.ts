import type {
  AnalysisResponse,
  ApiErrorBody,
  AppSettings,
  BatchResponse,
  Health,
  HistoryPage,
  ModelInfo,
  ModelMetrics,
  RiskLevel,
  Statistics,
  Verdict,
} from './types'

const BASE = '/api/v1'

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, init)
  } catch {
    throw new ApiError(0, 'network_error', 'Сервер недоступен. Проверьте, что backend запущен.')
  }
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const error = (body as ApiErrorBody | null)?.error
    throw new ApiError(
      response.status,
      error?.code ?? 'http_error',
      error?.message ?? `Ошибка запроса (${response.status})`,
    )
  }
  return body as T
}

const json = (method: string, data: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

export interface HistoryQuery {
  page?: number
  page_size?: number
  verdict?: Verdict | ''
  risk_level?: RiskLevel | ''
  search?: string
}

export const api = {
  health: () => request<Health>('/health'),
  analyze: (text: string, saveToHistory: boolean, storeText: boolean) =>
    request<AnalysisResponse>(
      '/analyze',
      json('POST', { text, save_to_history: saveToHistory, store_text: storeText }),
    ),
  analyzeBatch: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<BatchResponse>('/analyze/batch', { method: 'POST', body: form })
  },
  history: (query: HistoryQuery) => {
    const params = new URLSearchParams()
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== '') params.set(key, String(value))
    }
    return request<HistoryPage>(`/history?${params}`)
  },
  historyItem: (id: number) => request<AnalysisResponse>(`/history/${id}`),
  deleteHistoryItem: (id: number) => request<void>(`/history/${id}`, { method: 'DELETE' }),
  clearHistory: () => request<{ deleted: number }>('/history', { method: 'DELETE' }),
  statistics: (days = 30) => request<Statistics>(`/statistics?days=${days}`),
  modelInfo: () => request<ModelInfo>('/model/info'),
  modelMetrics: () => request<ModelMetrics>('/model/metrics'),
  settings: () => request<AppSettings>('/settings'),
  saveSettings: (settings: AppSettings) => request<AppSettings>('/settings', json('PUT', settings)),
}
