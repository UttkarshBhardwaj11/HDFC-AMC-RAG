import { useEffect, useRef, useState } from 'react'
import { apiUrl } from './config'
import { AnswerCard } from './components/AnswerCard'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { InsufficientCard } from './components/InsufficientCard'
import { RefusalCard } from './components/RefusalCard'
import { useChatStream } from './hooks/useChatStream'

export default function App() {
  const { messages, streaming, send, stop, retry, reset } = useChatStream()
  const [examples, setExamples] = useState<string[]>([])
  const thread = useRef<HTMLDivElement>(null)
  const pinned = useRef(true)

  useEffect(() => {
    fetch(apiUrl('/api/examples'))
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((data: { examples: string[] }) => setExamples(data.examples.slice(0, 3)))
      .catch(() => setExamples([]))
  }, [])

  useEffect(() => {
    const el = thread.current
    if (el && pinned.current) el.scrollTop = el.scrollHeight
  }, [messages])

  const onScroll = () => {
    const el = thread.current
    if (el) pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 48
  }

  return (
    <div className="flex h-full flex-col bg-white">
      <header className="border-b border-[color:var(--border)] px-4 py-3">
        <div className="mx-auto flex w-full max-w-[820px] items-center justify-between">
          <div>
            <h1 className="text-[15px] font-semibold text-[color:var(--text)]">Mutual Fund FAQ</h1>
            <p className="text-xs text-[color:var(--text-muted)]">Official HDFC scheme facts</p>
          </div>
          <span className="rounded-full bg-[color:var(--accent-soft)] px-3 py-1 text-[11px] font-medium text-[color:var(--accent)]">
            Facts only
          </span>
        </div>
      </header>

      <main
        ref={thread}
        onScroll={onScroll}
        className="min-h-0 flex-1 overflow-y-auto bg-[color:var(--surface-thread)]"
      >
        {messages.length === 0 ? (
          <EmptyState examples={examples} onPick={send} />
        ) : (
          <div
            role="log"
            aria-live="polite"
            aria-label="Conversation"
            className="mx-auto flex w-full max-w-[820px] flex-col gap-5 px-4 py-7"
          >
            {messages.map((message) =>
              message.role === 'user' ? (
                <div key={message.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-[var(--radius)] bg-[color:var(--accent)] px-4 py-3 text-[15px] leading-6 text-white">
                    {message.body}
                  </div>
                </div>
              ) : message.meta?.kind === 'refusal' ? (
                <RefusalCard key={message.id} message={message} />
              ) : message.meta?.kind === 'insufficient' ? (
                <InsufficientCard key={message.id} message={message} />
              ) : (
                <AnswerCard key={message.id} message={message} />
              ),
            )}
          </div>
        )}
      </main>

      <Composer
        onSend={send}
        onStop={stop}
        onRetry={retry}
        onNewChat={reset}
        streaming={streaming}
        canRetry={messages.some((m) => m.role === 'assistant' && Boolean(m.error))}
      />
    </div>
  )
}
