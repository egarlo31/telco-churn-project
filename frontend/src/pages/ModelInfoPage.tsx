import { useEffect, useState } from 'react'
import { loadModelInfo } from '../lib/modelInfo'
import type { ModelInfo } from '../types'
import { Badge, Card, ErrorBanner, Spinner } from '../components/ui'
import { formatMetric, formatPercent } from '../lib/format'

export function ModelInfoPage() {
  const [info, setInfo] = useState<ModelInfo | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    loadModelInfo()
      .then((value) => {
        if (active) setInfo(value)
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(caught instanceof Error ? caught.message : 'Could not load model information.')
        }
      })
    return () => {
      active = false
    }
  }, [])

  if (error) {
    return (
      <div className="space-y-6">
        <Header />
        <ErrorBanner message={error} />
      </div>
    )
  }

  if (!info) {
    return (
      <div className="space-y-6">
        <Header />
        <Spinner label="Loading model artifacts…" />
      </div>
    )
  }

  const selected = info.calibration.metrics_by_method.find(
    (method) => method.method === info.calibration.selected_method,
  )

  const metricRows = [
    {
      label: 'ROC-AUC',
      oof: info.threshold.oof_metrics.calibrated.roc_auc,
      test: info.metrics.calibrated.roc_auc,
    },
    {
      label: 'Average precision (PR-AUC)',
      oof: info.threshold.oof_metrics.calibrated.pr_auc,
      test: info.metrics.calibrated.pr_auc,
    },
    {
      label: 'Brier score',
      oof: info.threshold.oof_metrics.calibrated.brier,
      test: info.metrics.calibrated.brier,
    },
    {
      label: 'Log loss',
      oof: selected?.log_loss_mean,
      test: info.metrics.calibrated.log_loss,
    },
    {
      label: 'ECE (15 bins)',
      oof: info.threshold.oof_metrics.calibrated.ece,
      test: info.metrics.calibrated.ece,
    },
  ]

  const topShap = [...info.shap].sort((a, b) => b.meanAbsShap - a.meanAbsShap).slice(0, 10)
  const maxShap = topShap[0]?.meanAbsShap ?? 1

  return (
    <div className="space-y-6">
      <Header />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card title="Served artifact">
          <p className="break-all text-sm font-medium text-slate-200">
            {info.threshold.model_artifact}
          </p>
        </Card>
        <Card title="Calibration">
          <p className="text-sm font-medium text-slate-200">
            {info.threshold.calibration_method}
          </p>
        </Card>
        <Card title="Decision threshold">
          <p className="text-2xl font-semibold tabular-nums text-slate-50">
            {formatPercent(info.threshold.decision_threshold)}
          </p>
        </Card>
        <Card title="Evaluation samples">
          <p className="text-sm text-slate-300">
            OOF train: <span className="tabular-nums">{info.calibration.n_train}</span>
          </p>
          <p className="text-sm text-slate-300">
            Test: <span className="tabular-nums">{info.metrics.n_test}</span> (
            {info.metrics.n_test_positives} churners)
          </p>
        </Card>
      </div>

      <Card
        title="Model performance"
        subtitle="OOF metrics come from cross-fitted training predictions; test metrics come from one final locked evaluation."
        action={<Badge tone="info">artifact-backed</Badge>}
      >
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-800 text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                <th className="px-3 py-2">Metric</th>
                <th className="px-3 py-2">
                  OOF <span className="normal-case text-slate-600">(training, cross-fitted)</span>
                </th>
                <th className="px-3 py-2">
                  Test <span className="normal-case text-slate-600">(single final pass)</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {metricRows.map((row) => (
                <tr key={row.label}>
                  <td className="px-3 py-2 text-slate-300">{row.label}</td>
                  <td className="px-3 py-2 tabular-nums text-slate-200">
                    {row.oof === undefined ? 'n/a' : formatMetric(row.oof)}
                  </td>
                  <td className="px-3 py-2 tabular-nums text-slate-200">
                    {formatMetric(row.test)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
          The test set was exposed once during earlier development (baseline models), so the
          test column is a confirmatory second look, not a pristine holdout.
          {info.metrics.test_set_exposed_before ? ' Flagged by the artifact.' : ''}
        </p>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card
          title="Threshold selection"
          subtitle="Expected business cost on calibrated OOF probabilities"
          action={<Badge tone="warning">costs are hypothetical</Badge>}
        >
          <dl className="space-y-2 text-sm">
            <Row label="Served threshold" value={formatPercent(info.threshold.decision_threshold)} />
            <Row label="F1-optimal threshold" value={formatPercent(info.threshold.f1_optimal_threshold)} />
            <Row label="Raw cost minimum" value={formatPercent(info.threshold.raw_cost_minimum_threshold)} />
            <Row
              label="Cost of a false positive"
              value={`$${info.threshold.cost_false_positive.toFixed(0)}`}
            />
            <Row
              label="Cost of a false negative"
              value={`$${info.threshold.cost_false_negative.toFixed(0)}`}
            />
          </dl>
          <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
            Tie-break: {info.threshold.threshold_tie_break}.
          </p>
        </Card>

        <Card
          title="Global SHAP importance"
          subtitle="Mean absolute SHAP (raw LightGBM margin), aggregated by original feature"
        >
          <ul className="space-y-2">
            {topShap.map((feature) => (
              <li key={feature.originalFeature}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-slate-300">{feature.originalFeature}</span>
                  <span className="tabular-nums text-slate-500">
                    {feature.meanAbsShap.toFixed(3)}
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-800">
                  <div
                    className="h-1.5 rounded-full bg-cyan-500/70"
                    style={{ width: `${(feature.meanAbsShap / maxShap) * 100}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Source of these numbers">
        <p className="text-xs leading-relaxed text-slate-400">
          Read at runtime from the read-only artifact files served under{' '}
          <code className="rounded bg-slate-800 px-1 py-0.5">/model-info/</code>:
          {' '}decision_threshold.json, evaluation_metrics.json,
          calibration_selection.json and shap_global_importance.csv. Nothing on this page is
          computed or estimated by the browser.
        </p>
      </Card>
    </div>
  )
}

function Header() {
  return (
    <header>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-50">Model information</h1>
      <p className="mt-1 text-sm text-slate-500">
        Verified metrics and explanations from the serialized model artifacts.
      </p>
    </header>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium tabular-nums text-slate-200">{value}</dd>
    </div>
  )
}
