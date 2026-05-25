<template>
  <div class="message" :class="[message.role, message.kind]">
    <div class="message-top">
      <span class="role">{{ message.roleLabel }}</span>
      <span v-if="message.streaming" class="typing">输入中…</span>
    </div>

    <!-- 审核消息 -->
    <ReviewCard
      v-if="message.kind === 'review'"
      :message="message"
      @approve="$emit('approve', message)"
      @reject="$emit('reject', message)"
    />

    <!-- 方案消息 -->
    <PlanCard
      v-else-if="message.kind === 'plan'"
      :message="message"
    />

    <!-- 操作按钮消息 -->
    <div v-else-if="message.kind === 'actions'" class="action-group">
      <button
        v-for="action in message.actions"
        :key="action.label"
        class="action-btn"
        @click="action.onClick"
      >
        {{ action.label }}
      </button>
    </div>

    <!-- 普通文本消息 -->
    <p v-else>{{ message.content }}</p>
  </div>
</template>

<script setup>
import ReviewCard from './ReviewCard.vue'
import PlanCard from './PlanCard.vue'

defineProps({
  message: { type: Object, required: true },
})

defineEmits(['approve', 'reject'])
</script>

<style scoped>
.message {
  max-width: 82%;
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(51, 65, 85, 0.85);
  line-height: 1.6;
}
.message.user {
  margin-left: auto;
  background: rgba(37, 99, 235, 0.2);
}
.message.system {
  max-width: 100%;
  background: rgba(234, 179, 8, 0.12);
  border: 1px solid rgba(250, 204, 21, 0.25);
}
.message.plan {
  max-width: 100%;
  background: rgba(15, 118, 110, 0.15);
  border: 1px solid rgba(45, 212, 191, 0.2);
}
.message.review {
  max-width: 100%;
  background: rgba(124, 58, 237, 0.16);
  border: 1px solid rgba(196, 181, 253, 0.25);
}
.message-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 6px;
}
.role {
  display: inline-block;
  font-size: 12px;
  color: #93c5fd;
}
.typing {
  font-size: 12px;
  color: #cbd5e1;
}
.action-group {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 10px;
}
.action-btn {
  border: none;
  border-radius: 12px;
  padding: 12px 16px;
  cursor: pointer;
  background: rgba(71, 85, 105, 0.55);
  color: #e2e8f0;
}
p {
  margin: 0;
  white-space: pre-wrap;
}
</style>
