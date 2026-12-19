import { Disclaimer } from './Disclaimer'

type Props = {
  examples: string[]
  onPick: (question: string) => void
}

export function EmptyState({ examples, onPick }: Props) {
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col items-center px-4 pt-16 text-center sm:pt-24">
      <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-[color:var(--accent-soft)] text-[color:var(--accent)]">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M12 3 4 7v10l8 4 8-4V7l-8-4Z" stroke="currentColor" strokeWidth="1.6" />
          <path d="M12 7v10M8 9.5v5M16 9.5v5" stroke="currentColor" strokeWidth="1.6" />
        </svg>
      </div>
      <h1 className="text-[32px] font-semibold leading-tight tracking-tight text-[color:var(--text)]">
        Mutual Fund FAQ
      </h1>
      <p className="mt-3 max-w-md text-[15px] leading-relaxed text-[color:var(--text-muted)]">
        Ask a factual question about HDFC Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap
        or Small Cap Direct Growth. Answers come only from official Groww pages and
        HDFC scheme documents.
      </p>

      {examples.length > 0 && (
        <div className="mt-9 flex w-full flex-wrap justify-center gap-2" aria-label="Example questions">
          {examples.map((question) => (
            <button
              key={question}
              type="button"
              onClick={() => onPick(question)}
              className="rounded-full border border-[color:var(--border)] bg-white px-4 py-2 text-left text-[13px] text-[color:var(--text)] transition hover:border-[color:var(--accent)] hover:bg-[color:var(--accent-soft)]"
            >
              {question}
            </button>
          ))}
        </div>
      )}

      <Disclaimer className="mt-10" />
    </div>
  )
}
