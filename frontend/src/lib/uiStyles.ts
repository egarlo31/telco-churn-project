export function inputClass(invalid = false): string {
  return [
    'w-full rounded-lg border bg-slate-950/60 px-3 py-2 text-sm text-slate-100',
    'placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-cyan-500/60',
    invalid ? 'border-rose-500/60' : 'border-slate-700',
  ].join(' ')
}
