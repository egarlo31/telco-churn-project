import type {
  CalibrationSelection,
  EvaluationMetrics,
  ModelInfo,
  ShapImportance,
  ThresholdConfig,
} from '../types'

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(path)
  if (!response.ok) {
    throw new Error(`Could not load ${path} (HTTP ${response.status})`)
  }
  return (await response.json()) as T
}

export function parseShapCsv(text: string): ShapImportance[] {
  const lines = text.trim().split(/\r?\n/)
  const header = lines[0]?.split(',') ?? []
  const featureIndex = header.indexOf('original_feature')
  const shapIndex = header.indexOf('mean_abs_shap')
  const shareIndex = header.indexOf('share')

  if (featureIndex < 0 || shapIndex < 0) {
    throw new Error('Unexpected SHAP importance CSV header')
  }

  return lines.slice(1).filter(Boolean).map((line) => {
    const values = line.split(',')
    return {
      originalFeature: values[featureIndex],
      meanAbsShap: Number(values[shapIndex]),
      share: shareIndex >= 0 ? Number(values[shareIndex]) : 0,
    }
  })
}

/**
 * Model information is served as read-only artifact files next to the SPA.
 * Nothing is computed or invented in the browser.
 */
export async function loadModelInfo(): Promise<ModelInfo> {
  const [threshold, metrics, calibration, shapCsv] = await Promise.all([
    fetchJson<ThresholdConfig>('/model-info/decision_threshold.json'),
    fetchJson<EvaluationMetrics>('/model-info/evaluation_metrics.json'),
    fetchJson<CalibrationSelection>('/model-info/calibration_selection.json'),
    fetch('/model-info/shap_global_importance.csv').then(async (response) => {
      if (!response.ok) {
        throw new Error(`Could not load SHAP importance (HTTP ${response.status})`)
      }
      return response.text()
    }),
  ])

  return {
    threshold,
    metrics,
    calibration,
    shap: parseShapCsv(shapCsv),
  }
}
