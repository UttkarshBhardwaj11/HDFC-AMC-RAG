/// <reference types="vite/client" />

/** Same-origin by default in dev; point VITE_API_URL at the Render service in production. */
const base = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? ''

export function apiUrl(path: string): string {
  return `${base}${path}`
}
