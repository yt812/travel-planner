<template>
  <div class="card status-card">
    <h3>流程状态</h3>
    <div class="status-row">
      <span class="status-label">当前步骤</span>
      <span class="status-value">{{ currentStep || '等待开始' }}</span>
    </div>
    <div class="status-row">
      <span class="status-label">最终方案</span>
      <span class="status-value" :class="{ success: finalPlanReady }">{{ finalPlanReady ? '已生成' : '未生成' }}</span>
    </div>
    <div class="status-bar">
      <span v-for="item in nodes" :key="item.key" class="status-pill" :class="item.state">
        {{ item.label }}
      </span>
    </div>
  </div>
</template>

<script setup>
defineProps({
  nodes: { type: Array, default: () => [] },
  currentStep: { type: String, default: '' },
  finalPlanReady: { type: Boolean, default: false },
})
</script>

<style scoped>
.status-card { display: grid; gap: 10px; }
.status-row { display: flex; justify-content: space-between; gap: 12px; align-items: center; }
.status-label { color: #94a3b8; font-size: 13px; }
.status-value { color: #e2e8f0; font-weight: 600; }
.status-value.success { color: #34d399; }
.status-bar { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }
.status-pill {
  padding: 6px 10px; border-radius: 999px; font-size: 12px;
  background: rgba(71, 85, 105, 0.45); color: #cbd5e1;
}
.status-pill.active { background: rgba(59, 130, 246, 0.3); color: #dbeafe; }
.status-pill.done { background: rgba(16, 185, 129, 0.22); color: #d1fae5; }
h3 { margin: 0; color: #f8fafc; }
</style>
