<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { ExperimentRun } from '@/api/tracelab'
const props = defineProps<{run:ExperimentRun; runs:ExperimentRun[]}>()
const options = computed(() => props.runs.filter(r => r.experiment_id !== props.run.experiment_id))
const base = ref(props.runs[props.runs.findIndex(r => r.experiment_id === props.run.experiment_id)+1]?.experiment_id || options.value[0]?.experiment_id || '')
const before = computed(() => options.value.find(r => r.experiment_id === base.value))
watch(options, list => {
  if (!list.some(r => r.experiment_id === base.value)) base.value = list[0]?.experiment_id || ''
})
const groups = {metrics:'实验指标', hyperparams:'超参数'}
function entries(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object') return value == null ? {} : {记录:value}
  return value as Record<string, unknown>
}
function show(v: unknown) {
  if (v === undefined) return '—'
  if (v === null) return '缺失'
  if (typeof v === 'number' && !Number.isInteger(v)) return String(Number(v.toPrecision(9)))
  return typeof v === 'object' ? JSON.stringify(v) : String(v)
}
function rows(field: keyof typeof groups) {
  const a = entries(before.value?.[field]), b = entries(props.run[field])
  return [...new Set([...Object.keys(b), ...Object.keys(a)])].map(name => {
    const x = Object.hasOwn(a,name) ? a[name] : undefined
    const y = Object.hasOwn(b,name) ? b[name] : undefined
    const d = typeof x === 'number' && typeof y === 'number' ? y-x : NaN
    return {name, prev:show(x), now:show(y), diff:Number.isFinite(d) ? (d>0?'+':'')+Number(d.toPrecision(6)) :
      x === undefined || y === undefined ? '—' : show(x) === show(y) ? '相同' : '已变更'}
  })
}
</script>
<template>
  <div class="comparison">
    <h3>{{ run.run_name }}</h3>
    <p>{{ run.created_at.replace('T',' ') }}</p>
    <blockquote v-if="run.hypothesis_note">{{ run.hypothesis_note }}</blockquote>
    <label v-if="options.length">对照实验
      <select v-model="base" aria-label="对照实验">
        <option v-for="r in options" :key="r.experiment_id" :value="r.experiment_id">{{ r.run_name }} · {{ r.created_at.replace('T',' ') }} · {{ r.experiment_id }}</option>
      </select>
    </label>
    <p v-else>记录第二次实验后，可在这里对比每项变化。</p>
    <section v-for="(label,field) in groups" :key="field">
      <h4>{{ label }}</h4>
      <table v-if="rows(field).length">
        <thead><tr><th>名称</th><th v-if="before">对照</th><th>本次</th><th v-if="before">变化量</th></tr></thead>
        <tbody><tr v-for="r in rows(field)" :key="r.name">
          <td>{{ r.name }}</td><td v-if="before">{{ r.prev }}</td><td class="now">{{ r.now }}</td>
          <td v-if="before" :class="{changed:r.now!==r.prev}">{{ r.diff }}</td>
        </tr></tbody>
      </table>
      <p v-else>未上报{{ label }}</p>
    </section>
  </div>
</template>
<style scoped>
h3{font-size:20px;margin:0}p,th,label{color:var(--text-2)}h4{margin:24px 0 8px}
blockquote{margin:14px 0;border-left:2px solid var(--mint);padding:12px;background:var(--mint-soft)}
select{display:block;margin:6px 0;width:100%;background:var(--bg-soft);color:var(--text);border:1px solid var(--line-strong);padding:10px;border-radius:9px}
table{width:100%;table-layout:fixed;text-align:left;border-collapse:collapse;font-size:12px}
th,td{padding:10px 5px;border-bottom:1px solid var(--line)}td{font-family:var(--font-mono)}
.now{color:var(--cyan)}.changed{color:var(--amber)}
</style>
