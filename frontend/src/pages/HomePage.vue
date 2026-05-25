<template>
  <div class="page-shell">
    <Sidebar
      ref="sidebarRef"
      :session-id="chat.sessionId.value"
      :backend-status="backendStatus"
      :workflow-status="workflow.status.value"
      :workflow-nodes="workflow.nodes.value"
      :current-step="workflow.currentStep.value"
      :final-plan-ready="workflow.finalPlanReady.value"
      :loading="chat.loading.value"
      :history-refresh="historyRefresh"
      @submit-form="submitTripForm"
    />

    <main class="main-panel">
      <section class="chat-card">
        <div class="chat-header">
          <div>
            <h2>对话窗口</h2>
            <p>在左侧填写旅行信息后点击"一键规划"，结果将显示在这里。</p>
          </div>
        </div>

        <ChatWindow
          ref="chatWindowRef"
          :messages="messages"
          @approve="approveReview"
          @reject="rejectReview"
        />
      </section>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { travelApi } from '../api/travel'
import { useWorkflow } from '../composables/useWorkflow'
import { useChatStream } from '../composables/useChatStream'
import Sidebar from '../components/sidebar/Sidebar.vue'
import ChatWindow from '../components/chat/ChatWindow.vue'

// ── 状态 ──────────────────────────────────────────────
const workflow = useWorkflow()
const chat = useChatStream()

const messages = ref([
  { id: 1, role: 'assistant', roleLabel: '助手', content: '在左侧填写旅行信息后点击"一键规划"，我会帮你生成完整的旅行方案。', kind: 'text' },
])
const backendStatus = ref('未检查')

let messageId = 2
const historyRefresh = ref(0)
let pendingReviewId = ''
let pendingTripPayload = null
let pendingPausePayload = null

const sidebarRef = ref(null)
const chatWindowRef = ref(null)

// ── 消息工具 ──────────────────────────────────────────

function nextId() { return messageId++ }

function pushMsg(role, roleLabel, content, kind = 'text', extra = {}) {
  const msg = chat.createMessage(nextId(), role, roleLabel, content, kind, extra)
  messages.value.push(msg)
  return msg
}

function pushPlanMsg(plan) {
  const content = chat.formatPayload(plan)
  return pushMsg('assistant', '最终方案', content, 'plan', {
    plan,
    sections: chat.buildPlanSections(plan),
    summaryText: chat.planSummaryText(plan),
  })
}

async function scrollToBottom() {
  await nextTick()
  chatWindowRef.value?.scrollToBottom()
}

// ── 健康检查 ──────────────────────────────────────────

async function checkBackend() {
  try {
    const resp = await fetch('/health')
    backendStatus.value = resp.ok ? '可用' : '不可用'
  } catch {
    backendStatus.value = '不可用，请确认 FastAPI 已启动'
  }
}

// ── 表单一键规划 ──────────────────────────────────────

async function submitTripForm(payload) {
  if (!payload || chat.loading.value) return

  workflow.reset()
  chat.resetStream()
  pendingTripPayload = payload
  pendingReviewId = ''
  pendingPausePayload = null
  workflow.status.value = '正在准备确认'

  try {
    const { data } = await travelApi.prepare(payload)
    pendingReviewId = data.data?.review_id || data.review_id || ''
    const rp = data.review_prompt || `我已识别到你的旅行需求：${payload.departure_city} → ${payload.destination}，${payload.days}天，日期 ${payload.departure_date}-${payload.return_date}。请确认是否正确。`
    pushMsg('assistant', '助手', rp, 'review', {
      summaryItems: chat.reviewSummaryItems(payload),
      summary: payload,
      reviewId: pendingReviewId,
    })
    workflow.status.value = '等待人工审核'
  } catch (e) {
    pushMsg('assistant', '助手', '请求失败，请检查后端服务。')
    workflow.status.value = '出错'
  }
}

// ── 审核通过 ──────────────────────────────────────────

async function approveReview(msg) {
  const payload = pendingTripPayload
  if (!payload) {
    pushMsg('assistant', '助手', '当前旅行需求不完整，请先补全表单。')
    return
  }
  const reviewId = pendingPausePayload?.review_id || pendingReviewId || msg?.reviewId || ''
  if (!reviewId) {
    pushMsg('assistant', '助手', '审核会话已失效，请重新提交。')
    return
  }

  pushMsg('assistant', '助手', '好的，正在并行查询天气、景点、美食、市内路线、城际交通，请稍等……', 'text')
  workflow.reset()
  workflow.status.value = '正在生成方案'
  pendingReviewId = ''
  pendingPausePayload = null

  let finalPlanData = null

  await chat.startStream(
    { review_id: reviewId, confirmed: true, payload: { ...payload, confirmed: true } },
    {
      onStep(step) {
        workflow.status.value = '正在处理中'
        workflow.setStep(step.step, step.label, step.status || 'active')
        if (step.status === 'done') workflow.markDone(step.step)
      },
      onUIEvent(event) {
        if (event.text && event.type !== 'review') {
          pushMsg('assistant', '助手', event.text)
        }
      },
      onFinalPlan(planData) {
        finalPlanData = planData
        workflow.setPlannerDone()
      },
      onDone() {
        if (finalPlanData) {
          pushPlanMsg(finalPlanData)
          historyRefresh.value++
          workflow.status.value = '已完成'
        } else {
          workflow.status.value = '流程异常：未生成方案'
          pushMsg('assistant', '助手', '流程结束但未收到最终方案，请重试。')
        }
        workflow.markAllDone()
      },
      onError(message) {
        pushMsg('assistant', '助手', message || '生成失败，请检查网络后重试。')
        workflow.status.value = '生成失败'
      },
    },
    'resume'
  )

  await scrollToBottom()
}

// ── 审核拒绝 ──────────────────────────────────────────

async function rejectReview(msg) {
  const reviewId = pendingPausePayload?.review_id || pendingReviewId || ''
  chat.resetStream()
  workflow.status.value = '正在取消'

  try {
    await travelApi.rejectReview({
      review_id: reviewId,
      session_id: chat.sessionId.value || undefined,
      task_type: 'travel_plan',
      payload: { confirmed: false },
    })
  } catch {
    // 即使后端拒绝失败也继续前端流程
  }

  pushMsg('assistant', '助手', '好的，请重新修改旅行需求后再提交。')
  workflow.status.value = '等待修改'
  pendingReviewId = ''
  pendingPausePayload = null
  pendingTripPayload = null

  // 回填表单
  if (msg?.summary) {
    const tf = sidebarRef.value?.tripFormRef
    if (tf?.fillFromSummary) tf.fillFromSummary(msg.summary)
  }
}

onMounted(() => {
  checkBackend()
})
</script>

<style scoped>
.page-shell {
  display: grid;
  grid-template-columns: 320px 1fr;
  min-height: 100vh;
}
.main-panel { padding: 28px; }
.chat-card {
  background: rgba(15, 23, 42, 0.76);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 20px;
  box-shadow: 0 20px 45px rgba(2, 6, 23, 0.35);
  padding: 20px;
  min-height: calc(100vh - 56px);
  display: grid;
  grid-template-rows: auto 1fr;
}
.chat-header h2 { margin: 0; color: #f8fafc; }
.chat-header p { margin: 4px 0 0; color: #94a3b8; font-size: 14px; }

@media (max-width: 1100px) {
  .page-shell { grid-template-columns: 1fr; }
}
</style>
