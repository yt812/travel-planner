<template>
  <div ref="chatWindowRef" class="chat-window">
    <ChatMessage
      v-for="msg in messages"
      :key="msg.id"
      :message="msg"
      @approve="$emit('approve', msg)"
      @reject="$emit('reject', msg)"
    />
    <div v-if="messages.length === 0" class="empty-state">
      输入你的旅行需求开始规划吧
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import ChatMessage from './ChatMessage.vue'

defineProps({
  messages: { type: Array, default: () => [] },
})

const emit = defineEmits(['approve', 'reject'])
const chatWindowRef = ref(null)

async function scrollToBottom() {
  await nextTick()
  const el = chatWindowRef.value
  if (el) el.scrollTop = el.scrollHeight
}

defineExpose({ scrollToBottom })
</script>

<style scoped>
.chat-window {
  margin: 18px 0;
  padding: 16px;
  min-height: 360px;
  max-height: 620px;
  overflow: auto;
  border-radius: 16px;
  background: rgba(30, 41, 59, 0.7);
  display: grid;
  gap: 12px;
  align-content: start;
}
.empty-state {
  text-align: center;
  color: #94a3b8;
  padding: 40px;
}
</style>
