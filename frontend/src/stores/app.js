import { defineStore } from 'pinia'

export const useAppStore = defineStore('app', {
  state: () => ({
    sessionId: null,
    messages: []
  }),
  actions: {
    setSessionId(sessionId) {
      this.sessionId = sessionId
    }
  }
})
