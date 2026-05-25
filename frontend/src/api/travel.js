import { apiClient, streamChat } from './client'

const apiBase = '/api'

function streamFetch(endpoint, payload, onEvent) {
  const controller = new AbortController()
  fetch(apiBase + endpoint, {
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

export const travelApi = {
  chat(payload) {
    return apiClient.post('/chat', payload)
  },
  chatStream(payload, onEvent) {
    return streamChat(payload, onEvent)
  },
  prepare(payload) {
    return apiClient.post('/travel/prepare', payload)
  },
  plan(payload) {
    return apiClient.post('/travel/plan', payload)
  },
  planStream(payload, onEvent) {
    return streamFetch('/travel/plan/stream', payload, onEvent)
  },
  modify(payload) {
    return apiClient.post('/travel/modify', payload)
  },
  realtime(payload) {
    return apiClient.post('/travel/realtime', payload)
  },
  confirmReview(payload) {
    return apiClient.post('/review/confirm', payload)
  },
  resumeReview(payload) {
    return apiClient.post('/review/resume', payload)
  },
  resumeReviewStream(payload, onEvent) {
    return streamFetch('/review/resume/stream', payload, onEvent)
  },
  rejectReview(payload) {
    return apiClient.post('/review/reject', payload)
  },

  // 历史方案
  listPlans() {
    return apiClient.get('/plans')
  },
  getPlan(planId) {
    return apiClient.get(`/plans/${planId}`)
  },
  deletePlan(planId) {
    return apiClient.delete(`/plans/${planId}`)
  },
}
