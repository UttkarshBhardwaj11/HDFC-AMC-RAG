import type { Message } from '../types'
import { Disclaimer } from './Disclaimer'

function SourceRow({ message }: { message: Message }) {
  const source = message.source
  return (
    <div className="mt-4 min-h-[38px] border-t border-[color:var(--border)] pt-3">
      {source ? (
        <>
          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-[13px] text-[color:var(--accent)] underline underline-offset-2"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M14 5h5v5M19 5l-8 8" stroke="currentColor" strokeWidth="1.8" />
              <path d="M19 14v4a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h4" stroke="currentColor" strokeWidth="1.8" />
            </svg>
            Source: {source.name}
          </a>
          {source.snapshot_date && (
            <p className="mt-1 flex items-center gap-1.5 text-xs text-[color:var(--text-muted)]">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="1.8" />
                <path d="M12 7v5l3 2" stroke="currentColor" strokeWidth="1.8" />
              </svg>
              Last updated from sources: {source.snapshot_date}
            </p>
          )}
        </>
      ) : null}
    </div>
  )
}

export function AnswerCard({ message }: { message: Message }) {
  return (
    <div className="rounded-[var(--radius)] border border-[color:var(--border)] bg-white px-5 py-4 shadow-sm">
      <div className="mb-2 flex items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-[color:var(--accent)]">
          Answer
        </span>
        {message.streaming && <span className="text-xs text-[color:var(--text-muted)]">streaming…</span>}
      </div>
      <p className="whitespace-pre-wrap text-[15px] leading-7 text-[color:var(--text)]">
        {message.body}
        {message.streaming && <span className="ml-0.5 inline-block animate-pulse">▍</span>}
      </p>
      {message.error && (
        <div className="mt-3 rounded-[var(--radius-sm)] bg-red-50 px-3 py-2 text-sm text-[color:var(--danger)]">
          {message.error}
        </div>
      )}
      <SourceRow message={message} />
      {!message.source && !message.streaming && <Disclaimer className="mt-2" />}
    </div>
  )
}
