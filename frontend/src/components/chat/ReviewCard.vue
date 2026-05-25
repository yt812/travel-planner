<template>
  <div class="review-panel">
    <p class="review-text">{{ message.content }}</p>
    <div v-if="message.summaryItems?.length" class="review-summary-inline">
      <div v-for="item in message.summaryItems" :key="item.label" class="review-summary-item">
        <span class="review-summary-label">{{ item.label }}</span>
        <span class="review-summary-value">{{ item.value }}</span>
      </div>
    </div>
    <div class="action-group">
      <button class="action-btn approve-btn" @click="$emit('approve')">通过</button>
      <button class="action-btn reject-btn" @click="$emit('reject')">不通过</button>
    </div>
  </div>
</template>

<script setup>
defineProps({
  message: { type: Object, required: true },
})

defineEmits(['approve', 'reject'])
</script>

<style scoped>
.review-panel { display: grid; gap: 10px; }
.review-text { margin: 0; color: #e2e8f0; }
.review-summary-inline {
  display: grid; gap: 8px; padding: 10px 12px;
  border-radius: 12px;
  background: rgba(30, 41, 59, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
}
.review-summary-item { display: flex; justify-content: space-between; gap: 12px; color: #cbd5e1; font-size: 13px; }
.review-summary-label { color: #94a3b8; }
.review-summary-value { text-align: right; }
.action-group { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 10px; }
.action-btn { border: none; border-radius: 12px; padding: 12px 16px; cursor: pointer; }
.approve-btn { background: linear-gradient(135deg, #10b981, #059669); color: white; }
.reject-btn { background: rgba(239, 68, 68, 0.18); color: #fecaca; }
</style>
