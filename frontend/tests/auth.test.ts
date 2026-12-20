import { describe, expect, it } from 'vitest'
import { encodeBasicAuth } from '../src/lib/auth'

describe('encodeBasicAuth', () => {
  it('encodes ASCII credentials', () => {
    expect(encodeBasicAuth({ username: 'user', password: 'pass' })).toBe(
      'Basic dXNlcjpwYXNz',
    )
  })

  it('encodes non-Latin-1 characters as UTF-8', () => {
    // echo -n 'üser:päss' | base64
    expect(encodeBasicAuth({ username: 'üser', password: 'päss' })).toBe(
      'Basic w7xzZXI6cMOkc3M=',
    )
  })

  it('does not persist anything', () => {
    encodeBasicAuth({ username: 'user', password: 'pass' })
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })
})
