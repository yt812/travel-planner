<template>
  <aside class="sidebar">
    <div>
      <p class="eyebrow">LangGraph · Vue · FastAPI</p>
      <h1>旅游助手</h1>
      <p class="subtitle">左侧查看当前会话与系统能力，右侧直接和助手对话。</p>
    </div>

    <div class="card">
      <h3>当前会话</h3>
      <p class="muted" :title="sessionId">{{ shortSessionId || '暂无会话' }}</p>
      <p><strong>后端：</strong>{{ backendStatus }}</p>
      <p><strong>状态：</strong>{{ workflowStatus }}</p>
    </div>

    <WorkflowStatus
      :nodes="workflowNodes"
      :current-step="currentStep"
      :final-plan-ready="finalPlanReady"
    />

    <PlanHistory ref="planHistoryRef" />

    <TripForm
      ref="tripFormRef"
      :disabled="loading"
      @submit="(payload) => $emit('submit-form', payload)"
    />
  </aside>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import TripForm from './TripForm.vue'
import WorkflowStatus from './WorkflowStatus.vue'
import PlanHistory from './PlanHistory.vue'

const props = defineProps({
  sessionId: { type: String, default: '' },
  backendStatus: { type: String, default: '未检查' },
  workflowStatus: { type: String, default: '等待输入' },
  workflowNodes: { type: Array, default: () => [] },
  currentStep: { type: String, default: '' },
  finalPlanReady: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  historyRefresh: { type: Number, default: 0 },
})

defineEmits(['submit-form'])

const shortSessionId = computed(() => {
  const id = props.sessionId
  if (!id) return ''
  return id.length > 12 ? id.slice(0, 8) + '…' : id
})

const tripFormRef = ref(null)
const planHistoryRef = ref(null)

watch(() => props.historyRefresh, () => {
  planHistoryRef.value?.refresh()
})

function refreshHistory() {
  planHistoryRef.value?.refresh()
}

defineExpose({ tripFormRef, refreshHistory })
</script>

<style scoped>
.sidebar {
  padding: 28px;
  border-right: 1px solid rgba(148, 163, 184, 0.15);
  background: rgba(15, 23, 42, 0.7);
  backdrop-filter: blur(14px);
  overflow-y: auto;
  max-height: 100vh;
}
.eyebrow { text-transform: uppercase; letter-spacing: 0.12em; color: #38bdf8; font-size: 12px; }
.subtitle, .muted { color: #94a3b8; }
h1 { color: #f8fafc; margin: 8px 0; }
.card {
  background: rgba(15, 23, 42, 0.76);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 20px;
  box-shadow: 0 20px 45px rgba(2, 6, 23, 0.35);
  padding: 18px;
  margin-top: 18px;
}
.feature-list { margin: 0; padding-left: 18px; color: #cbd5e1; line-height: 1.8; }
p { margin: 4px 0; color: #cbd5e1; }
</style>
