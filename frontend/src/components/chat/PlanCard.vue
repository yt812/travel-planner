<template>
  <div class="plan-layout">
    <!-- 方案头部 -->
    <div class="plan-hero">
      <div>
        <p class="plan-kicker">旅行方案</p>
        <h3>{{ message.summaryText || '完整方案' }}</h3>
        <p class="plan-summary">{{ message.plan?.destination || message.plan?.subtitle || message.content }}</p>
      </div>
      <div class="plan-badge">已生成</div>
    </div>

    <!-- 天气 + 交通高亮卡片 -->
    <div class="highlight-cards" v-if="hasHighlights">
      <div class="highlight-card weather-card" v-if="weatherText">
        <span class="highlight-icon">🌤️</span>
        <div>
          <p class="highlight-label">天气建议</p>
          <p class="highlight-text">{{ weatherText }}</p>
        </div>
      </div>
      <div class="highlight-card transport-card" v-if="routeText">
        <span class="highlight-icon">🚗</span>
        <div>
          <p class="highlight-label">交通建议</p>
          <p class="highlight-text">{{ routeText }}</p>
        </div>
      </div>
    </div>

    <!-- 每日行程时间线 -->
    <div class="timeline-section" v-if="message.sections?.daily_plan?.length">
      <h4 class="timeline-header">📅 每日行程安排</h4>
      <div class="timeline">
        <div v-for="(day, idx) in message.sections.daily_plan" :key="idx" class="timeline-day">
          <div class="timeline-marker">
            <span class="day-badge">Day {{ day.day || idx + 1 }}</span>
            <div class="timeline-line"></div>
          </div>
          <div class="timeline-card">
            <h5 class="day-title">{{ day.title || `第${day.day || idx + 1}天` }}</h5>
            <div class="day-slots">
              <div v-if="day.morning" class="day-slot morning">
                <span class="slot-icon">🌅</span>
                <div>
                  <span class="slot-label">上午</span>
                  <p>{{ day.morning }}</p>
                </div>
              </div>
              <div v-if="day.midday" class="day-slot midday">
                <span class="slot-icon">☀️</span>
                <div>
                  <span class="slot-label">中午</span>
                  <p>{{ day.midday }}</p>
                </div>
              </div>
              <div v-if="day.afternoon" class="day-slot afternoon">
                <span class="slot-icon">🌤️</span>
                <div>
                  <span class="slot-label">下午</span>
                  <p>{{ day.afternoon }}</p>
                </div>
              </div>
              <div v-if="day.evening" class="day-slot evening">
                <span class="slot-icon">🌙</span>
                <div>
                  <span class="slot-label">晚上</span>
                  <p>{{ day.evening }}</p>
                </div>
              </div>
              <div v-if="day.notes" class="day-slot notes">
                <span class="slot-icon">📝</span>
                <div>
                  <span class="slot-label">备注</span>
                  <p>{{ day.notes }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 预算明细 -->
    <div class="budget-card" v-if="message.plan?.budget_breakdown && Object.keys(message.plan.budget_breakdown).length">
      <h4>💰 费用预估</h4>
      <div class="budget-grid">
        <div v-for="(val, key) in message.plan.budget_breakdown" :key="key" class="budget-item" :class="{ total: key === '总计' }">
          <span class="budget-label">{{ key }}</span>
          <span class="budget-value">{{ val }}</span>
        </div>
      </div>
    </div>

    <!-- 温馨提示 -->
    <div class="tips-card" v-if="message.sections?.warm_tips || message.sections?.tips?.length">
      <h4>💡 温馨提示</h4>
      <div v-if="message.sections.warm_tips" class="tips-content">{{ message.sections.warm_tips }}</div>
      <ul v-if="message.sections?.tips?.length" class="tips-list">
        <li v-for="tip in message.sections.tips" :key="tip">{{ tip }}</li>
      </ul>
    </div>

    <!-- 原始详情 -->
    <details class="plan-details">
      <summary>查看原始详情</summary>
      <pre>{{ message.content }}</pre>
    </details>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  message: { type: Object, required: true },
})

const weatherText = computed(() => {
  const w = props.message.sections?.weather
  return w && w !== '暂无天气建议' ? w : ''
})

const routeText = computed(() => {
  const r = props.message.sections?.route
  return r && r !== '暂无交通建议' ? r : ''
})

const hasHighlights = computed(() => !!(weatherText.value || routeText.value))
</script>

<style scoped>
.plan-layout { display: grid; gap: 16px; }
.plan-hero {
  display: flex; justify-content: space-between; align-items: flex-start; gap: 16px;
  padding: 18px; border-radius: 18px;
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.18), rgba(124, 58, 237, 0.14));
  border: 1px solid rgba(96, 165, 250, 0.22);
}
.plan-kicker { margin: 0 0 6px; color: #93c5fd; font-size: 12px; text-transform: uppercase; letter-spacing: 0.14em; }
.plan-summary { margin: 8px 0 0; color: #cbd5e1; }
.plan-badge { padding: 8px 12px; border-radius: 999px; background: rgba(16, 185, 129, 0.18); color: #a7f3d0; font-size: 12px; white-space: nowrap; }
h3 { margin: 0; color: #f8fafc; }

.highlight-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }
.highlight-card { display: flex; gap: 14px; padding: 18px; border-radius: 16px; border: 1px solid rgba(148, 163, 184, 0.14); align-items: flex-start; }
.highlight-card.weather-card { background: linear-gradient(135deg, rgba(14, 165, 233, 0.12), rgba(56, 189, 248, 0.06)); border-color: rgba(56, 189, 248, 0.25); }
.highlight-card.transport-card { background: linear-gradient(135deg, rgba(168, 85, 247, 0.12), rgba(192, 132, 252, 0.06)); border-color: rgba(192, 132, 252, 0.25); }
.highlight-icon { font-size: 28px; flex-shrink: 0; }
.highlight-label { margin: 0 0 6px; color: #93c5fd; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; }
.highlight-text { margin: 0; color: #e2e8f0; line-height: 1.7; font-size: 14px; }

.timeline-section { padding: 4px 0; }
.timeline-header { margin: 0 0 18px; color: #f8fafc; font-size: 16px; }
.timeline { display: grid; gap: 0; }
.timeline-day { display: grid; grid-template-columns: 60px 1fr; gap: 16px; }
.timeline-marker { display: flex; flex-direction: column; align-items: center; }
.day-badge { display: inline-block; padding: 6px 10px; border-radius: 999px; background: linear-gradient(135deg, #2563eb, #7c3aed); color: #fff; font-size: 11px; font-weight: 700; white-space: nowrap; }
.timeline-line { width: 2px; flex: 1; min-height: 20px; margin-top: 8px; background: linear-gradient(to bottom, rgba(99, 102, 241, 0.5), rgba(148, 163, 184, 0.1)); }
.timeline-day:last-child .timeline-line { background: none; }
.timeline-card { padding: 16px 18px; border-radius: 16px; background: rgba(30, 41, 59, 0.7); border: 1px solid rgba(148, 163, 184, 0.12); margin-bottom: 8px; }
.day-title { margin: 0 0 14px; color: #f8fafc; font-size: 15px; font-weight: 700; }
.day-slots { display: grid; gap: 10px; }
.day-slot { display: flex; gap: 12px; padding: 12px 14px; border-radius: 12px; background: rgba(15, 23, 42, 0.55); border-left: 3px solid transparent; align-items: flex-start; }
.day-slot.morning { border-left-color: #f59e0b; }
.day-slot.midday { border-left-color: #ef4444; }
.day-slot.afternoon { border-left-color: #3b82f6; }
.day-slot.evening { border-left-color: #8b5cf6; }
.day-slot.notes { border-left-color: #6b7280; background: rgba(107, 114, 128, 0.08); }
.slot-icon { font-size: 18px; flex-shrink: 0; margin-top: 1px; }
.slot-label { display: inline-block; margin-bottom: 4px; color: #94a3b8; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; }
.day-slot p { margin: 0; color: #e2e8f0; line-height: 1.7; }

.tips-card { padding: 18px; border-radius: 16px; background: linear-gradient(135deg, rgba(16, 185, 129, 0.1), rgba(52, 211, 153, 0.04)); border: 1px solid rgba(52, 211, 153, 0.22); }
.tips-card h4 { margin: 0 0 12px; color: #f8fafc; }
.tips-content { color: #d1fae5; line-height: 1.8; }
.tips-list { margin: 0; padding-left: 18px; color: #d1fae5; line-height: 1.8; }

.budget-card { padding: 18px; border-radius: 16px; background: linear-gradient(135deg, rgba(251, 191, 36, 0.08), rgba(245, 158, 11, 0.04)); border: 1px solid rgba(251, 191, 36, 0.2); }
.budget-card h4 { margin: 0 0 14px; color: #f8fafc; }
.budget-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.budget-item { display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; border-radius: 10px; background: rgba(30, 41, 59, 0.6); }
.budget-item.total { background: rgba(251, 191, 36, 0.12); border: 1px solid rgba(251, 191, 36, 0.25); }
.budget-label { color: #94a3b8; font-size: 13px; }
.budget-value { color: #e2e8f0; font-size: 14px; font-weight: 600; }
.budget-item.total .budget-value { color: #fbbf24; font-size: 15px; }

.plan-details { padding: 16px; border-radius: 18px; background: rgba(15, 23, 42, 0.72); border: 1px solid rgba(148, 163, 184, 0.15); }
.plan-details summary { cursor: pointer; color: #93c5fd; font-weight: 600; }
pre { white-space: pre-wrap; font-family: inherit; margin: 0; font-size: 12px; color: #94a3b8; max-height: 300px; overflow: auto; }

@media (max-width: 1100px) {
  .timeline-day { grid-template-columns: 48px 1fr; }
}
</style>
