import type { Credentials } from '../types'

/**
 * Encode HTTP Basic credentials without losing non-Latin-1 characters.
 * `btoa` only accepts binary strings, so the UTF-8 bytes are mapped first.
 */
export function encodeBasicAuth(credentials: Credentials): string {
  const bytes = new TextEncoder().encode(
    `${credentials.username}:${credentials.password}`,
  )
  let binary = ''
  for (const byte of bytes) {
    binary += String.fromCharCode(byte)
  }
  return `Basic ${btoa(binary)}`
}
