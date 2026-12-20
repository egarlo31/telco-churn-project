import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createApi } from '../lib/api'
import type { Credentials } from '../types'
import { PrimaryButton } from './ui'
import { inputClass } from '../lib/uiStyles'

export function LoginPage({ onLogin }: { onLogin: (credentials: Credentials) => void }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const credentials = { username: username.trim(), password }
      // Validate against a protected endpoint before entering the app.
      await createApi(credentials).listCustomers(0, 1)
      onLogin(credentials)
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        setError('Invalid username or password.')
      } else {
        setError(caught instanceof Error ? caught.message : 'Login failed.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-cyan-500/15 text-lg font-bold text-cyan-300">
            TC
          </span>
          <h1 className="text-xl font-semibold text-slate-50">Telco Churn AI</h1>
          <p className="mt-1 text-sm text-slate-500">
            Sign in to manage customers and request churn predictions.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/60 p-6"
        >
          <div>
            <label htmlFor="username" className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-400">
              Username
            </label>
            <input
              id="username"
              name="username"
              autoComplete="username"
              required
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              className={inputClass()}
            />
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-400">
              Password
            </label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className={inputClass()}
            />
          </div>

          {error && (
            <p role="alert" className="text-sm text-rose-400">
              {error}
            </p>
          )}

          <PrimaryButton type="submit" loading={loading} className="w-full">
            Sign in
          </PrimaryButton>

          <p className="text-center text-[11px] leading-relaxed text-slate-500">
            Credentials are kept in memory for this tab only. They are never
            written to browser storage.
          </p>
        </form>
      </div>
    </div>
  )
}
