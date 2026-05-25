import { ref } from 'vue'
import { travelApi } from '../api/travel'

export function useChatStream() {
  const sessionId = ref('')
  const loading = ref(false)
  let abortFn = null

  function resetStream() {
    if (abortFn) {
      abortFn()
      abortFn = null
    }
  }

  function createMessage(id, role, roleLabel, content, kind = 'text', extra = {}) {
    return { id, role, roleLabel, content: normalizeContent(content), kind, ...extra }
  }

  function normalizeContent(content) {
    if (content === null || content === undefined) return ''
    if (typeof content === 'string') return content
    if (typeof content === 'object') return formatPayload(content)
    return String(content)
  }

  function formatPayload(payload) {
    if (!payload) return '暂无内容'
    if (typeof payload === 'string') return payload
    if (Array.isArray(payload)) return payload.map((item) => formatPayload(item)).join('\n')
    if (typeof payload === 'object') {
      return Object.entries(payload)
        .map(([key, value]) => {
          if (value === null || value === undefined || value === '') return ''
          if (Array.isArray(value)) return `${key}：${value.map((item) => formatPayload(item)).join('；')}`
          if (typeof value === 'object') return `${key}：\n${formatPayload(value)}`
          return `${key}：${value}`
        })
        .filter(Boolean)
        .join('\n')
    }
    return String(payload)
  }

  function reviewSummaryItems(payload) {
    if (!payload) return []
    return [
      { label: '出发地', value: payload.departure_city || '待填写' },
      { label: '目的地', value: payload.destination || '待填写' },
      { label: '天数', value: `${payload.days || '待填写'} 天` },
      { label: '日期', value: `${payload.departure_date || ''} - ${payload.return_date || ''}`.trim() },
    ]
  }

  function buildPlanSections(plan) {
    if (!plan || typeof plan !== 'object') return null
    return {
      summary: plan.summary || `${plan.destination || '目的地'} ${plan.days || 3} 天游玩方案`,
      weather: plan.weather?.advice || '暂无天气建议',
      route: plan.route?.advice || '暂无交通建议',
      warm_tips: plan.warm_tips || '',
      daily_plan: Array.isArray(plan.daily_plan) ? plan.daily_plan : [],
      tips: Array.isArray(plan.tips) ? plan.tips : [],
    }
  }

  function planSummaryText(plan) {
    if (!plan || typeof plan !== 'object') return '旅行方案已生成'
    const title = plan.title || `${plan.departure_city || '出发地'} → ${plan.destination || '目的地'} ${plan.days || 3} 日游`
    const subtitle = plan.subtitle || ''
    return subtitle ? `${title}｜${subtitle}` : title
  }

  function hasWeatherOrTransport(sections) {
    if (!sections) return false
    const w = sections.weather
    const r = sections.route
    return (w && w !== '暂无天气建议') || (r && r !== '暂无交通建议')
  }

  /**
   * 统一处理 SSE 事件流。
   * @param {object} requestPayload - 发送给后端的请求体
   * @param {object} handlers - 事件处理回调
   *   handlers.onSession(id)
   *   handlers.onStep(step)           // { step, label, status }
   *   handlers.onPause(pause)         // 审核暂停
   *   handlers.onUIEvent(event)       // 通用 UI 事件
   *   handlers.onFinalPlan(plan)      // 最终方案
   *   handlers.onAssistant(text)      // 助手文本
   *   handlers.onDone()               // 流程结束
   *   handlers.onError(message)       // 错误
   * @param {'chat'|'resume'} mode - 流类型
   */
  async function startStream(requestPayload, handlers, mode = 'chat') {
    resetStream()
    loading.value = true

    const streamFn = mode === 'resume' ? travelApi.resumeReviewStream : travelApi.chatStream

    try {
      abortFn = streamFn(requestPayload, (event) => {
        if (event.type === 'session') {
          sessionId.value = event.session_id || sessionId.value
          handlers.onSession?.(sessionId.value)
          return
        }
        if (event.type === 'step') {
          handlers.onStep?.(event.step || {})
          return
        }
        if (event.type === 'pause') {
          handlers.onPause?.(event.pause || event.event || {})
          return
        }
        if (event.type === 'event') {
          handlers.onUIEvent?.(event.event || {})
          return
        }
        if (event.type === 'final_plan') {
          const planData = event.final_plan?.plan || event.final_plan || event.plan || event.data || null
          if (planData && planData.source === 'agent_execution') {
            handlers.onFinalPlan?.(planData)
          }
          return
        }
        if (event.type === 'assistant') {
          handlers.onAssistant?.(event.text || '')
          return
        }
        if (event.type === 'error') {
          handlers.onError?.(event.message || '未知错误')
          return
        }
        if (event.type === 'done') {
          handlers.onDone?.()
          return
        }
      })
    } catch (error) {
      handlers.onError?.(error?.message || '发送失败，请检查后端服务是否启动。')
    } finally {
      loading.value = false
    }
  }

  return {
    sessionId,
    loading,
    startStream,
    resetStream,
    createMessage,
    normalizeContent,
    formatPayload,
    reviewSummaryItems,
    buildPlanSections,
    planSummaryText,
    hasWeatherOrTransport,
  }
}
