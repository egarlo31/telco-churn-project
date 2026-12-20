interface ProbabilityGaugeProps {
  probability: number
  threshold: number
}

export function ProbabilityGauge({ probability, threshold }: ProbabilityGaugeProps) {
  const probabilityPercent = Math.min(100, Math.max(0, probability * 100))
  const thresholdPercent = Math.min(100, Math.max(0, threshold * 100))
  const positive = probability >= threshold

  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between">
        <span className="text-xs uppercase tracking-wide text-slate-400">
          Calibrated churn probability
        </span>
        <span
          data-testid="churn-probability"
          className="text-2xl font-semibold tabular-nums text-slate-50"
        >
          {probabilityPercent.toFixed(1)}%
        </span>
      </div>

      <div
        role="img"
        aria-label={`Churn probability ${probabilityPercent.toFixed(1)} percent, decision threshold ${thresholdPercent.toFixed(1)} percent`}
        className="relative h-3 w-full rounded-full bg-slate-800"
      >
        <div
          className={`absolute inset-y-0 left-0 rounded-full ${positive ? 'bg-gradient-to-r from-amber-500 to-rose-500' : 'bg-gradient-to-r from-emerald-500 to-cyan-500'}`}
          style={{ width: `${probabilityPercent}%` }}
        />
        <div
          className="absolute -top-1.5 h-6 w-0.5 rounded bg-white"
          style={{ left: `calc(${thresholdPercent}% - 1px)` }}
          title={`Decision threshold ${thresholdPercent.toFixed(1)}%`}
        />
      </div>

      <div className="mt-1 flex justify-between text-[11px] text-slate-500">
        <span>0%</span>
        <span>Threshold {thresholdPercent.toFixed(1)}%</span>
        <span>100%</span>
      </div>
    </div>
  )
}
