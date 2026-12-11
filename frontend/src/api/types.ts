// Mirrors backend/app/schemas.py (see docs/API.md).
export type RiskLevel = 'low' | 'medium' | 'high'
export type Verdict = 'phishing' | 'legitimate'
export type Severity = 'low' | 'medium' | 'high'

export interface TextSpan {
  start: number
  end: number
  text?: string | null
}

export interface Indicator {
  id: string
  category: 'url' | 'content' | 'style'
  severity: Severity
  title: string
  description: string
  matches: TextSpan[]
}

export interface ModelFactor {
  feature: string
  label: string
  block: 'word' | 'char' | 'stat'
  contribution: number
  spans: TextSpan[]
}

export interface Thresholds {
  low: number
  decision: number
  high: number
}

export interface AnalysisResponse {
  id: number | null
  created_at: string
  verdict: Verdict
  is_phishing: boolean
  phishing_probability: number
  risk_level: RiskLevel
  thresholds: Thresholds
  explanation: {
    summary: string
    model_factors_phishing: ModelFactor[]
    model_factors_legitimate: ModelFactor[]
    contribution_totals: Record<string, number>
  }
  indicators: Indicator[]
  recommendations: string[]
  analyzed_text: string | null
  language: string
  model_applicable: boolean
  warnings: string[]
  truncated: boolean
  model_version: string
  processing_time_ms: number
  text_stored: boolean
}

export interface HistoryItem {
  id: number
  created_at: string
  verdict: Verdict
  risk_level: RiskLevel
  phishing_probability: number
  indicator_ids: string[]
  message_length: number
  language: string
  model_version: string
  processing_time_ms: number
  text_stored: boolean
  preview: string | null
}

export interface HistoryPage {
  items: HistoryItem[]
  total: number
  page: number
  page_size: number
}

export interface Statistics {
  total: number
  phishing: number
  legitimate: number
  by_risk_level: Record<RiskLevel, number>
  daily: { date: string; total: number; phishing: number; legitimate: number }[]
  indicator_frequency: { id: string; title: string; count: number }[]
  average_processing_time_ms: number | null
  note: string
}

export interface Health {
  status: 'ok' | 'degraded'
  model_loaded: boolean
  model_version: string | null
  model_error: string | null
  database: boolean
  version: string
}

export interface AppSettings {
  history_enabled: boolean
  store_text_by_default: boolean
}

export interface BatchItem {
  row: number
  text_preview: string
  verdict: Verdict | null
  phishing_probability: number | null
  risk_level: RiskLevel | null
  indicator_ids: string[]
  error: string | null
}

export interface BatchResponse {
  total: number
  analyzed: number
  failed: number
  phishing: number
  items: BatchItem[]
  model_version: string
  processing_time_ms: number
}

export interface BinaryMetrics {
  accuracy: number
  precision: number
  recall: number
  f1: number
  roc_auc: number
  pr_auc: number
  false_positive_rate: number
  false_negative_rate: number
  confusion_matrix: { tn: number; fp: number; fn: number; tp: number }
  support: { legitimate: number; phishing: number }
  brier_score?: number
}

export interface ModelComparisonEntry {
  title: string
  params: Record<string, number>
  cv: { f1_mean: number; f1_std: number; pr_auc_mean: number }
  val: BinaryMetrics
  test: BinaryMetrics
  classifier_train_seconds: number
  predict_ms_per_message: number
}

export interface GroupMetric {
  n: number
  phishing: number
  legitimate: number
  recall: number | null
  false_positive_rate: number | null
}

export interface ModelMetrics {
  source: string
  generated_at: string
  environment: Record<string, string | number>
  feature_config: Record<string, unknown>
  final_model: {
    model_key: string
    title: string
    params: Record<string, number>
    selection_rule: string
    calibration: string
    thresholds: Thresholds & { target_recall_for_low: number; target_precision_for_high: number }
    val_calibrated: BinaryMetrics
    test_calibrated: BinaryMetrics
    test_uncalibrated_brier: number | null
    test_risk_distribution: Record<RiskLevel, { legitimate: number; phishing: number }>
    test_by_source: Record<string, GroupMetric>
    test_by_channel: Record<string, GroupMetric>
    end_to_end_ms_per_message: number
    n_features: number
  }
  comparison: Record<string, ModelComparisonEntry>
  ablation: { name: string; n_features: number; val: BinaryMetrics }[]
  error_counts: Record<string, number>
  /** Results of scripts/experiments_ru.py; null if the RU/EN experiments were not run. */
  bilingual: BilingualSummary | null
}

/** Metrics of one model on one evaluation set (labelled sets) or flagged share (one-class sets). */
export interface LanguageEvalResult {
  precision?: number
  recall?: number
  f1?: number
  roc_auc?: number
  pr_auc?: number
  false_positive_rate?: number
  brier_score?: number
  support?: { legitimate: number; phishing: number }
  n?: number
  flagged_as_phishing?: number
}

export type EvalSet = 'en_test' | 'ru_test' | 'ru_live' | 'ru_unk' | 'ru_spam'

export interface BilingualSummary {
  generated_at: string
  data: Record<string, unknown>
  experiments: { key: string; title: string; results: Partial<Record<EvalSet, LanguageEvalResult>> }[]
  final: {
    model_key: string
    results: Partial<Record<EvalSet, LanguageEvalResult>>
    risk_levels: Partial<Record<EvalSet, Record<string, unknown>>>
    paired_test_agreement: { n: number; same_class: number; mean_abs_prob_diff: number } | null
    latency_ms_per_message: number | null
  }
}

export interface ModelInfo {
  name: string
  model_version: string
  model_key: string
  algorithm: string
  params: Record<string, number>
  feature_config: Record<string, unknown>
  n_features: number
  thresholds: Thresholds
  calibration: string
  trained_at: string
  dataset: { sha256_12: string; train: number; val: number; test: number; languages: string[] }
  metrics_test: Record<string, number>
  metrics_test_by_language?: Record<string, Record<string, number>>
  independently_tested_languages?: string[]
  artifact_sha256: string
  dataset_sources: Record<
    string,
    { file: string; rows_in_file: number; rows_selected: number; description: string }
  > | null
  dataset_statistics: {
    total: number
    label_counts: Record<string, number>
    by_split_label: Record<string, Record<string, number>>
    by_source_label: Record<string, Record<string, number>>
  } | null
  limitations: string[]
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown }
}
