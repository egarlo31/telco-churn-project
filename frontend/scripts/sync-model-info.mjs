// Copy the verified model artifacts into Vite's public directory for local
// development (the Docker image does this at build time instead).
import { cp, mkdir } from 'node:fs/promises'

const files = [
  'decision_threshold.json',
  'evaluation_metrics.json',
  'calibration_selection.json',
  'shap_global_importance.csv',
]

await mkdir('public/model-info', { recursive: true })
for (const file of files) {
  await cp(`../artifacts/${file}`, `public/model-info/${file}`)
}
console.log(`Copied ${files.length} model artifacts to public/model-info`)
