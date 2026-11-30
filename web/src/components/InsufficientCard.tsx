import type { Message } from '../types'
import { Disclaimer } from './Disclaimer'

/** Muted response for "I don't have that information" with the closest in-scope source. */
export function InsufficientCard({ message }: { message: Message }) {
  return (
    <div className="rounded-[var(--radius)] border border-[color:var(--border)] bg-[color:var(--surface-muted)] px-5 py-4">
      <div className="mb-2 flex items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-[color:var(--text-muted)]">
          No verified answer
        </span>
        {message.streaming && <span className="text-xs text-[color:var(--text-muted)]">streaming…</span>}
      </div>
      <p className="whitespace-pre-wrap text-[15px] leading-7 text-[color:var(--text-muted)]">
        {message.body}
        {message.streaming && <span className="ml-0.5 inline-block animate-pulse">▍</span>}
      </p>
      {message.source && (
        <a
          href={message.source.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-3 inline-flex items-center gap-1.5 text-[13px] text-[color:var(--accent)] underline underline-offset-2"
        >
          Closest source: {message.source.name}
        </a>
      )}
      {!message.source && !message.streaming && <Disclaimer className="mt-2" />}
    </div>
  )
}
