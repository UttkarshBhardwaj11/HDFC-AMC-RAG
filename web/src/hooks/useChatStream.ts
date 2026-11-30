import { useCallback, useRef, useState } from 'react'
import type { Message, Meta, Source } from '../types'
import { apiUrl } from '../config'

const API = apiUrl('/api/chat')

function sessionId(): string {
  const key = 'mf-faq-session'
  let id = sessionStorage.getItem(key)
  if (!id) {
    id = Math.random().toString(36).slice(2, 14)
    sessionStorage.setItem(key, id)
  }
  return id
}

type Frame = { event: string; data: Record<string, unknown> }

function parseFrames(chunk: string): Frame[] {
  const out: Frame[] = []
  for (const block of chunk.split('\n\n')) {
    const lines = block.split('\n')
    const event = lines.find((l) => l.startsWith('event: '))?.slice(7)
    const raw = lines.find((l) => l.startsWith('data: '))?.slice(6)
    if (event && raw) {
      try {
        out.push({ event, data: JSON.parse(raw) as Record<string, unknown> })
      } catch {
        // ignore partial frames
      }
    }
  }
  return out
}

export function useChatStream() {
  const [messages, setMessages] = useState<Message[]>([])
  const [streaming, setStreaming] = useState(false)
  const abort = useRef<AbortController | null>(null)
  const lastQuestion = useRef('')

  const stop = useCallback(() => {
    abort.current?.abort()
    abort.current = null
    setStreaming(false)
    setMessages((prev) => prev.map((m) => ({ ...m, streaming: false })))
  }, [])

  const send = useCallback(async (text: string) => {
    const question = text.trim()
    if (!question || streaming) return
    lastQuestion.current = question
    const assistantId = `${Date.now()}-a`
    setMessages((prev) => [
      ...prev,
      { id: `${Date.now()}-u`, role: 'user', body: question },
      { id: assistantId, role: 'assistant', body: '', streaming: true },
    ])
    setStreaming(true)

    const controller = new AbortController()
    abort.current = controller
    const patch = (fn: (m: Message) => Message) =>
      setMessages((prev) => prev.map((m) => (m.id === assistantId ? fn(m) : m)))

    try {
      const response = await fetch(API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: question, session_id: sessionId() }),
        signal: controller.signal,
      })
      if (!response.ok || !response.body) {
        throw new Error(response.status === 429 ? 'Too many requests. Try again shortly.' : 'Request failed')
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      for (;;) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const boundary = buffer.lastIndexOf('\n\n')
        if (boundary === -1) continue
        const complete = buffer.slice(0, boundary + 2)
        buffer = buffer.slice(boundary + 2)
        for (const frame of parseFrames(complete)) {
          if (frame.event === 'token') {
            patch((m) => ({ ...m, body: m.body + String(frame.data.delta ?? '') }))
          } else if (frame.event === 'meta') {
            patch((m) => ({ ...m, meta: frame.data as unknown as Meta }))
          } else if (frame.event === 'source') {
            patch((m) => ({ ...m, source: frame.data as unknown as Source }))
          } else if (frame.event === 'error') {
            patch((m) => ({ ...m, error: String(frame.data.message ?? 'Something went wrong.') }))
          }
        }
      }
    } catch (error) {
      if ((error as Error).name !== 'AbortError') {
        patch((m) => ({ ...m, error: 'I couldn’t reach the service. Please try again.' }))
      }
    } finally {
      setStreaming(false)
      abort.current = null
      patch((m) => ({ ...m, streaming: false }))
    }
  }, [streaming])

  const retry = useCallback(() => send(lastQuestion.current), [send])
  const reset = useCallback(() => {
    stop()
    setMessages([])
    sessionStorage.removeItem('mf-faq-session')
  }, [stop])

  return { messages, streaming, send, stop, retry, reset }
}
