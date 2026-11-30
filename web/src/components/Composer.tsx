import { useEffect, useRef, useState } from 'react'
import { Disclaimer } from './Disclaimer'

type Props = {
  onSend: (text: string) => void
  onStop: () => void
  onRetry: () => void
  onNewChat: () => void
  streaming: boolean
  canRetry: boolean
}

export function Composer({ onSend, onStop, onRetry, onNewChat, streaming, canRetry }: Props) {
  const [value, setValue] = useState('')
  const ref = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [value])

  const submit = () => {
    if (!value.trim() || streaming) return
    onSend(value)
    setValue('')
  }

  return (
    <div className="border-t border-[color:var(--border)] bg-white/95 px-4 pb-4 pt-3 backdrop-blur">
      <div className="mx-auto w-full max-w-[820px]">
        <div className="flex items-end gap-2 rounded-[var(--radius)] border border-[color:var(--border)] bg-white p-2 shadow-sm">
          <label htmlFor="question" className="sr-only">
            Your question
          </label>
          <textarea
            id="question"
            ref={ref}
            rows={1}
            value={value}
            maxLength={500}
            placeholder="Ask about an HDFC scheme…"
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault()
                submit()
              }
            }}
            className="max-h-40 min-h-[36px] flex-1 resize-none bg-transparent px-2 py-2 text-[15px] text-[color:var(--text)] placeholder:text-[color:var(--text-muted)] focus:outline-none"
          />
          {streaming ? (
            <button
              type="button"
              onClick={onStop}
              className="rounded-[var(--radius-sm)] bg-[color:var(--surface-muted)] px-4 py-2 text-sm font-medium text-[color:var(--text)] hover:bg-[color:var(--border)]"
            >
              Stop
            </button>
          ) : (
            <button
              type="button"
              onClick={submit}
              disabled={!value.trim()}
              className="rounded-[var(--radius-sm)] bg-[color:var(--accent)] px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Send
            </button>
          )}
        </div>
        <div className="mt-2 flex items-center justify-between gap-3">
          <Disclaimer />
          <div className="flex items-center gap-3">
            <span className="text-[11px] tabular-nums text-[color:var(--text-muted)]">
              {value.length}/500
            </span>
            {canRetry && (
              <button type="button" onClick={onRetry} className="text-xs text-[color:var(--accent)] underline">
                Retry
              </button>
            )}
            <button type="button" onClick={onNewChat} className="text-xs text-[color:var(--text-muted)] underline">
              New chat
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
