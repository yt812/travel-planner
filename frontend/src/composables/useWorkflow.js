import { ref } from 'vue'

const DEFAULT_NODES = [
  { key: 'analysis', label: '分析', state: 'idle' },
  { key: 'weather', label: '天气', state: 'idle' },
  { key: 'attraction', label: '景点', state: 'idle' },
  { key: 'food', label: '美食', state: 'idle' },
  { key: 'transport', label: '城际交通', state: 'idle' },
  { key: 'route', label: '景点间路线', state: 'idle' },
  { key: 'planner', label: '方案', state: 'idle' },
]

export function useWorkflow() {
  const nodes = ref(DEFAULT_NODES.map((n) => ({ ...n })))
  const currentStep = ref('')
  const currentStepLabel = ref('')
  const finalPlanReady = ref(false)
  const status = ref('等待输入')

  function reset() {
    currentStep.value = ''
    currentStepLabel.value = ''
    finalPlanReady.value = false
    status.value = '等待输入'
    nodes.value.forEach((n) => { n.state = 'idle' })
  }

  function setStep(stepKey, label, stepStatus) {
    currentStep.value = stepKey
    currentStepLabel.value = label || stepKey
    const node = nodes.value.find((n) => n.key === stepKey)
    if (node) node.state = stepStatus || 'active'
  }

  function markDone(stepKey) {
    const node = nodes.value.find((n) => n.key === stepKey)
    if (node) node.state = 'done'
  }

  function markAllDone() {
    nodes.value.forEach((n) => {
      if (n.state === 'active') n.state = 'done'
    })
  }

  function setPlannerDone() {
    const node = nodes.value.find((n) => n.key === 'planner')
    if (node) node.state = 'done'
    finalPlanReady.value = true
  }

  return { nodes, currentStep, currentStepLabel, finalPlanReady, status, reset, setStep, markDone, markAllDone, setPlannerDone }
}
