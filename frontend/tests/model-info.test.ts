import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadModelInfo, parseShapCsv } from '../src/lib/modelInfo'

const shapCsv = `original_feature,mean_abs_shap,share
Contract,0.85,0.34
tenure,0.26,0.10
`

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('parseShapCsv', () => {
  it('parses features and values', () => {
    expect(parseShapCsv(shapCsv)).toEqual([
      { originalFeature: 'Contract', meanAbsShap: 0.85, share: 0.34 },
      { originalFeature: 'tenure', meanAbsShap: 0.26, share: 0.1 },
    ])
  })

  it('rejects an unexpected header', () => {
    expect(() => parseShapCsv('foo,bar\n1,2')).toThrow('Unexpected SHAP')
  })
})

describe('loadModelInfo', () => {
  it('loads all four artifact files', async () => {
    const files: Record<string, unknown> = {
      '/model-info/decision_threshold.json': {
        schema_version: 1,
        decision_threshold: 0.2,
        calibration_method: 'sigmoid_lgbm',
      },
      '/model-info/evaluation_metrics.json': { schema_version: 1, calibrated: {} },
      '/model-info/calibration_selection.json': { schema_version: 1, selected_method: 'sigmoid_lgbm' },
    }

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: string) => {
        if (input.endsWith('.csv')) {
          return { ok: true, text: async () => shapCsv }
        }
        return { ok: true, json: async () => files[input] }
      }),
    )

    const info = await loadModelInfo()

    expect(info.threshold.decision_threshold).toBe(0.2)
    expect(info.calibration.selected_method).toBe('sigmoid_lgbm')
    expect(info.shap).toHaveLength(2)
  })

  it('throws a clear error when an artifact is missing', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({ ok: false, status: 404, text: async () => '', json: async () => ({}) })),
    )

    await expect(loadModelInfo()).rejects.toThrow('HTTP 404')
  })
})
