import axios from 'axios'

// Docker nginx 或 Vite proxy 都会把 /api 转发到后端
const apiBase = '/api'

export const apiClient = axios.create({
  baseURL: apiBase,
  timeout: 300000,
})

export function streamChat(payload, onEvent) {
  const controller = new AbortController()
  fetch(`${apiBase}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal: controller.signal,
  }).then(async (response) => {
    const reader = response.body?.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    while (reader) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parts = buffer.split('\n\n')
      buffer = parts.pop() || ''
      parts.forEach((part) => {
        const line = part.split('\n').find((item) => item.startsWith('data: '))
        if (!line) return
        try {
          onEvent(JSON.parse(line.replace(/^data: /, '')))
        } catch {
          // ignore malformed event
        }
      })
    }
  })
  return () => controller.abort()
}
