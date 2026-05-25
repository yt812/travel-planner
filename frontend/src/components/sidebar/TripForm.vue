<template>
  <div class="card form-card">
    <h3>旅行信息表单</h3>
    <p class="muted">请填写必填项，未填的可选项会采用默认值。</p>
    <div class="form-grid">
      <label class="field">
        <span>出发地 *</span>
        <input v-model="form.departure_city" type="text" placeholder="如：南京" />
      </label>
      <label class="field">
        <span>目的地 *</span>
        <input v-model="form.destination" type="text" placeholder="如：汉中" />
      </label>
      <label class="field">
        <span>出发日期 *</span>
        <input v-model="form.departure_date" type="text" placeholder="如：5.17" />
      </label>
      <label class="field">
        <span>返回日期 *</span>
        <input v-model="form.return_date" type="text" placeholder="如：5.19" />
      </label>
      <label class="field">
        <span>旅行天数 *</span>
        <input v-model.number="form.days" type="number" min="1" max="30" placeholder="如：3" />
      </label>
      <label class="field">
        <span>人数</span>
        <input v-model.number="form.travelers" type="number" min="1" max="20" placeholder="默认 1 人" />
      </label>
      <label class="field full-width">
        <span>预算</span>
        <input v-model.number="form.budget" type="number" min="0" placeholder="可选，如：2420" />
      </label>
      <label class="field full-width">
        <span>偏好风格</span>
        <input v-model="form.preferencesText" type="text" placeholder="可选，如：文化、人文、美食、亲子" />
      </label>
    </div>
    <div class="form-actions">
      <button class="primary-btn send-btn" @click="handleSubmit" :disabled="disabled">一键规划</button>
    </div>
  </div>
</template>

<script setup>
import { reactive } from 'vue'

defineProps({
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['submit'])

const form = reactive({
  departure_city: '',
  destination: '',
  departure_date: '',
  return_date: '',
  days: 3,
  travelers: 1,
  budget: '',
  preferencesText: '',
})

function parsePreferences(text) {
  return String(text || '')
    .split(/[、,，\s]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function buildPayload() {
  return {
    destination: form.destination.trim(),
    departure_city: form.departure_city.trim(),
    days: Number(form.days || 0),
    departure_date: form.departure_date.trim(),
    return_date: form.return_date.trim(),
    budget: form.budget ? Number(form.budget) : null,
    travelers: Number(form.travelers || 1),
    preferences: parsePreferences(form.preferencesText),
    start_date: form.departure_date && form.return_date ? `${form.departure_date}-${form.return_date}` : null,
    end_date: form.return_date || null,
  }
}

function validate(payload) {
  return Boolean(payload.departure_city && payload.destination && payload.days && payload.departure_date && payload.return_date)
}

function fillFromSummary(summary) {
  if (!summary) return
  form.departure_city = summary.departure_city || form.departure_city
  form.destination = summary.destination || form.destination
  form.departure_date = summary.departure_date || form.departure_date
  form.return_date = summary.return_date || form.return_date
  form.days = summary.days || form.days
  form.travelers = summary.travelers || form.travelers
  form.budget = summary.budget || form.budget
  form.preferencesText = Array.isArray(summary.preferences) ? summary.preferences.join('、') : form.preferencesText
}

defineExpose({ form, buildPayload, validate, fillFromSummary })

function handleSubmit() {
  const payload = buildPayload()
  if (!validate(payload)) return
  emit('submit', payload)
}
</script>

<style scoped>
.form-card { }
.muted { color: #94a3b8; font-size: 13px; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
.field { display: grid; gap: 4px; }
.field span { font-size: 12px; color: #94a3b8; }
.field input {
  width: 100%;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.2);
  background: rgba(15, 23, 42, 0.9);
  color: #e2e8f0;
  padding: 8px 10px;
  font-size: 13px;
}
.full-width { grid-column: 1 / -1; }
.form-actions { display: grid; gap: 8px; margin-top: 12px; }
.primary-btn, .ghost-btn, .send-btn {
  border: none; border-radius: 12px; padding: 12px 16px; cursor: pointer;
}
.primary-btn { background: linear-gradient(135deg, #2563eb, #7c3aed); color: white; }
.primary-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.ghost-btn { background: rgba(71, 85, 105, 0.55); color: #e2e8f0; }
h3 { margin: 0; color: #f8fafc; }
</style>
