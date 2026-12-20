export interface Credentials {
  username: string
  password: string
}

export type AppPage = 'dashboard' | 'customers' | 'predict' | 'model'

export interface Customer {
  customerId: string
  gender: string
  seniorCitizen: number
  partner: string
  dependents: string
  phoneService: string
  multipleLines: string
  internetService: string
  onlineSecurity: string
  onlineBackup: string
  deviceProtection: string
  techSupport: string
  streamingTv: string
  streamingMovies: string
  contract: string
  paperlessBilling: string
  paymentMethod: string
  tenure: number
  monthlyCharges: number
  totalCharges: number
  churn: string | null
}

export type CustomerPayload = Omit<Customer, 'churn'> & { churn: string | null }

export interface Page<T> {
  content: T[]
  totalElements: number
  totalPages: number
  number: number
  size: number
  first: boolean
  last: boolean
}

export interface PredictionResponse {
  requestId: number
  predictionId: number
  customerId: string
  churnProbability: number
  churnPrediction: boolean
  decisionThreshold: number
  modelVersion: string
  createdAt: string
}

export interface ThresholdMetrics {
  roc_auc: number
  pr_auc: number
  brier: number
  ece: number
}

export interface ThresholdConfig {
  schema_version: number
  decision_threshold: number
  model_artifact: string
  calibration_method: string
  f1_optimal_threshold: number
  raw_cost_minimum_threshold: number
  threshold_tie_break: string
  cost_false_positive: number
  cost_false_negative: number
  costs_are_hypothetical: boolean
  oof_metrics: {
    calibrated: ThresholdMetrics
    uncalibrated: ThresholdMetrics
  }
  generated_at_utc: string
}

export interface EvaluationMetrics {
  schema_version: number
  served_model_artifact: string
  calibration_method: string
  decision_threshold: number
  n_test: number
  n_test_positives: number
  calibrated: {
    roc_auc: number
    pr_auc: number
    brier: number
    log_loss: number
    ece: number
    metrics_at_thresholds: Record<string, Record<string, number>>
  }
  uncalibrated_reference: {
    roc_auc: number
    pr_auc: number
    brier: number
    log_loss: number
    ece: number
    threshold: number
  }
  test_set_exposed_before: boolean
  generated_at_utc: string
}

export interface CalibrationMethodMetrics {
  method: string
  brier_mean: number
  brier_std: number
  log_loss_mean: number
  ece_mean: number
  ece_std: number
  roc_auc_mean: number
  ap_mean: number
  mean_probability: number
}

export interface CalibrationSelection {
  schema_version: number
  selected_method: string
  selection_rule: string
  n_train: number
  test_data_used: boolean
  metrics_by_method: CalibrationMethodMetrics[]
  generated_at_utc: string
}

export interface ShapImportance {
  originalFeature: string
  meanAbsShap: number
  share: number
}

export interface ModelInfo {
  threshold: ThresholdConfig
  metrics: EvaluationMetrics
  calibration: CalibrationSelection
  shap: ShapImportance[]
}
