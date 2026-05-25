<template>
  <div class="card history-card">
    <h3>历史方案</h3>
    <div v-if="loading" class="muted">加载中…</div>
    <div v-else-if="plans.length === 0" class="muted">暂无历史方案</div>
    <div v-else class="plan-list">
      <div
        v-for="plan in plans"
        :key="plan.id"
        class="plan-item"
        :class="{ active: activeId === plan.id }"
        @click="selectPlan(plan)"
      >
        <div class="plan-item-main">
          <span class="plan-item-title">{{ plan.title || plan.destination + ' ' + plan.days + '日游' }}</span>
          <span class="plan-item-meta">{{ plan.departure_city }} → {{ plan.destination }} · {{ plan.days }}天</span>
          <span class="plan-item-date">{{ plan.created_at?.slice(0, 10) || '' }}</span>
        </div>
        <button class="delete-btn" @click.stop="handleDelete(plan.id)" title="删除">✕</button>
      </div>
    </div>

    <!-- 方案详情弹出层 -->
    <Teleport to="body">
      <div v-if="detailVisible" class="detail-backdrop" @click.self="detailVisible = false">
        <div class="detail-drawer">
          <div class="detail-header">
            <h3>{{ detailPlan?.title || '方案详情' }}</h3>
            <button class="icon-btn" @click="detailVisible = false">✕</button>
          </div>
          <div v-if="detailLoading" class="muted">加载中…</div>
          <div v-else-if="detailPlan" class="detail-body">
            <div class="detail-meta">
              <span>{{ detailPlan.departure_city }} → {{ detailPlan.destination }}</span>
              <span>{{ detailPlan.days }} 天</span>
              <span>{{ detailPlan.depart_date }}</span>
            </div>
            <div class="detail-section" v-if="detailPlan.plan?.warm_tips">
              <h4>温馨提示</h4>
              <p>{{ detailPlan.plan.warm_tips }}</p>
            </div>
            <div class="detail-section" v-if="detailPlan.plan?.daily_plan?.length">
              <h4>每日行程</h4>
              <div v-for="(day, idx) in detailPlan.plan.daily_plan" :key="idx" class="detail-day">
                <h5>Day {{ day.day || idx + 1 }} · {{ day.title || '' }}</h5>
                <p v-if="day.morning">🌅 上午：{{ day.morning }}</p>
                <p v-if="day.midday">☀️ 中午：{{ day.midday }}</p>
                <p v-if="day.afternoon">🌤️ 下午：{{ day.afternoon }}</p>
                <p v-if="day.evening">🌙 晚上：{{ day.evening }}</p>
              </div>
            </div>
            <div class="detail-section" v-if="detailPlan.plan?.budget_breakdown">
              <h4>预算估算</h4>
              <div class="budget-grid">
                <div v-for="(val, key) in detailPlan.plan.budget_breakdown" :key="key" class="budget-item">
                  <span class="budget-label">{{ key }}</span>
                  <span class="budget-value">{{ val }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { travelApi } from '../../api/travel'

const plans = ref([])
const loading = ref(false)
const activeId = ref('')
const detailVisible = ref(false)
const detailPlan = ref(null)
const detailLoading = ref(false)

async function loadPlans() {
  loading.value = true
  try {
    const { data } = await travelApi.listPlans()
    plans.value = data.plans || []
  } catch {
    plans.value = []
  } finally {
    loading.value = false
  }
}

async function selectPlan(plan) {
  activeId.value = plan.id
  detailVisible.value = true
  detailLoading.value = true
  detailPlan.value = null
  try {
    const { data } = await travelApi.getPlan(plan.id)
    detailPlan.value = data
  } catch {
    detailPlan.value = null
  } finally {
    detailLoading.value = false
  }
}

async function handleDelete(planId) {
  try {
    await travelApi.deletePlan(planId)
    plans.value = plans.value.filter((p) => p.id !== planId)
    if (activeId.value === planId) {
      activeId.value = ''
      detailVisible.value = false
    }
  } catch {
    // ignore
  }
}

function refresh() {
  loadPlans()
}

defineExpose({ refresh })

onMounted(() => {
  loadPlans()
})
</script>

<style scoped>
.history-card h3 { margin: 0 0 10px; color: #f8fafc; }
.muted { color: #94a3b8; font-size: 13px; }
.plan-list { display: grid; gap: 6px; max-height: 280px; overflow: auto; }
.plan-item {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 12px; border-radius: 12px; cursor: pointer;
  background: rgba(30, 41, 59, 0.6); border: 1px solid rgba(148, 163, 184, 0.1);
  transition: background 0.15s;
}
.plan-item:hover { background: rgba(37, 99, 235, 0.12); }
.plan-item.active { border-color: rgba(59, 130, 246, 0.4); background: rgba(37, 99, 235, 0.1); }
.plan-item-main { display: grid; gap: 2px; flex: 1; min-width: 0; }
.plan-item-title { color: #e2e8f0; font-weight: 600; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.plan-item-meta { color: #94a3b8; font-size: 12px; }
.plan-item-date { color: #64748b; font-size: 11px; }
.delete-btn {
  border: none; background: none; color: #64748b; cursor: pointer;
  font-size: 14px; padding: 4px 8px; border-radius: 6px; flex-shrink: 0;
}
.delete-btn:hover { background: rgba(239, 68, 68, 0.15); color: #fca5a5; }

/* Detail drawer */
.detail-backdrop {
  position: fixed; inset: 0; background: rgba(2, 6, 23, 0.65);
  backdrop-filter: blur(6px); display: flex; justify-content: flex-end; z-index: 50;
}
.detail-drawer {
  width: min(480px, 100%); height: 100%; overflow-y: auto;
  background: rgba(15, 23, 42, 0.98); border-left: 1px solid rgba(148, 163, 184, 0.16);
  box-shadow: -20px 0 45px rgba(2, 6, 23, 0.5); padding: 24px;
}
.detail-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.detail-header h3 { margin: 0; color: #f8fafc; }
.icon-btn { border: none; background: rgba(71, 85, 105, 0.6); color: #e2e8f0; width: 36px; height: 36px; border-radius: 12px; cursor: pointer; font-size: 18px; }
.detail-meta { display: flex; gap: 16px; color: #94a3b8; font-size: 13px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 1px solid rgba(148, 163, 184, 0.1); }
.detail-section { margin-bottom: 18px; }
.detail-section h4 { color: #93c5fd; font-size: 14px; margin: 0 0 8px; }
.detail-section p { color: #cbd5e1; line-height: 1.7; margin: 4px 0; font-size: 14px; }
.detail-day { padding: 10px 0; border-bottom: 1px solid rgba(148, 163, 184, 0.06); }
.detail-day h5 { color: #f8fafc; margin: 0 0 6px; font-size: 14px; }
.budget-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.budget-item { display: flex; justify-content: space-between; padding: 8px 12px; border-radius: 8px; background: rgba(30, 41, 59, 0.6); }
.budget-label { color: #94a3b8; font-size: 13px; }
.budget-value { color: #e2e8f0; font-size: 13px; font-weight: 600; }
</style>
