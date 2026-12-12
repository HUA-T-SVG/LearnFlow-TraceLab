<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  FlaskConical, Cpu, Database, Activity, Workflow, Download, RotateCcw, Quote
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import CacheLab from '@/components/lab/CacheLab.vue'
import VmLab from '@/components/lab/VmLab.vue'
import TcpLab from '@/components/lab/TcpLab.vue'
import PvLab from '@/components/lab/PvLab.vue'
import { downloadText } from '@/utils/format'

type TabId = 'cache' | 'vm' | 'tcp' | 'pv'

const tabs: Array<{ id: TabId; label: string; sub: string; icon: any }> = [
  { id: 'cache', label: 'Cache 命中率', sub: '容量 / 映射方式 → 地址位划分', icon: Cpu },
  { id: 'vm', label: '虚拟内存', sub: '页大小 / 帧数 → 缺页曲线', icon: Database },
  { id: 'tcp', label: 'TCP 拥塞控制', sub: '丢包参数 → cwnd 演化', icon: Activity },
  { id: 'pv', label: 'PV 与死锁', sub: '信号量 → 进程状态机', icon: Workflow }
]

const active = ref<TabId>('cache')
const cacheRef = ref<any>()
const vmRef = ref<any>()
const tcpRef = ref<any>()
const pvRef = ref<any>()

const currentTab = computed(() => tabs.find(t => t.id === active.value) || tabs[0])

function currentRef() {
  return {
    cache: cacheRef.value,
    vm: vmRef.value,
    tcp: tcpRef.value,
    pv: pvRef.value
  }[active.value]
}

function resetActive() {
  currentRef()?.reset?.()
  ElMessage.info('已重置当前实验参数')
}

function exportReport() {
  const text = currentRef()?.buildReport?.()
  if (!text) {
    ElMessage.warning('当前实验还没有可导出的数据')
    return
  }
  downloadText(`408仿真实验报告-${currentTab.value.label}.md`, text)
  ElMessage.success('实验报告已导出')
}
</script>

<template>
  <div class="lab-page">
    <PageHeader
      eyebrow="408 SIMULATION LAB"
      title="408 仿真实验室"
      desc="拖动参数，实时观察原理：Cache 命中率与地址位划分、缺页曲线、TCP 拥塞窗口、PV 状态机与死锁。给 408 补上它缺失的实验课。"
    >
      <template #actions>
        <button class="btn-ghost" @click="resetActive"><RotateCcw :size="14" /> 重置参数</button>
        <button class="btn-primary" @click="exportReport"><Download :size="14" /> 导出实验报告</button>
      </template>
    </PageHeader>

    <div class="lab-banner">
      <span class="chip cyan"><FlaskConical :size="11" /> LIVE SIMULATION</span>
      <span class="lab-banner-quote"><Quote :size="12" /> 题库告诉你答案，实验室让你看见原理。</span>
      <span class="lab-banner-meta">4 个实验 · 参数实时仿真 · 可导出实验报告</span>
    </div>

    <div class="lab-tabs">
      <button
        v-for="t in tabs" :key="t.id" class="lab-tab" :class="{ on: active === t.id }"
        @click="active = t.id"
      >
        <span class="lt-icon"><component :is="t.icon" :size="17" /></span>
        <span class="lt-text"><b>{{ t.label }}</b><span>{{ t.sub }}</span></span>
      </button>
    </div>

    <CacheLab v-if="active === 'cache'" ref="cacheRef" />
    <VmLab v-else-if="active === 'vm'" ref="vmRef" />
    <TcpLab v-else-if="active === 'tcp'" ref="tcpRef" />
    <PvLab v-else ref="pvRef" />
  </div>
</template>

<style>
.lab-banner { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 14px; }
.lab-banner-quote { display: inline-flex; align-items: center; gap: 6px; font-size: 10px; color: var(--text-3); }
.lab-banner-quote svg { color: var(--cyan); flex: 0 0 auto; }
.lab-banner-meta { margin-left: auto; font-size: 9px; color: var(--text-3); }

.lab-tabs { display: flex; gap: 10px; margin-bottom: 16px; position: relative; z-index: 3; }
.lab-tab {
  flex: 1 1 0; display: flex; align-items: center; gap: 10px; padding: 11px 12px; border-radius: 13px;
  border: 1px solid rgba(122, 170, 255, 0.2); background: #0a1526;
  text-align: left; cursor: pointer; transition: 0.2s; min-width: 0;
}
.lab-tab:hover { border-color: var(--line-strong); transform: translateY(-1px); }
.lab-tab.on {
  border-color: rgba(34, 211, 238, 0.5);
  background: linear-gradient(120deg, rgba(34, 211, 238, 0.16), rgba(139, 92, 246, 0.1));
  box-shadow: 0 0 22px rgba(34, 211, 238, 0.14);
}
.lt-icon {
  width: 34px; height: 34px; border-radius: 10px; flex: 0 0 auto; display: grid; place-items: center;
  color: var(--cyan); background: rgba(34, 211, 238, 0.08); border: 1px solid rgba(34, 211, 238, 0.22);
}
.lab-tab.on .lt-icon { background: var(--grad); color: #04121a; border-color: transparent; }
.lt-text { min-width: 0; }
.lt-text b { display: block; font-size: 11.5px; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lt-text span { display: block; font-size: 8.5px; color: var(--text-3); margin-top: 2px; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.lab-grid {
  display: grid; gap: 16px; align-items: stretch;
  grid-template-columns: 330px minmax(0, 1fr);
  grid-template-areas: 'control viz' 'insight chart';
}
.lab-control { grid-area: control; }
.lab-viz { grid-area: viz; }
.lab-chart-card { grid-area: chart; }
.lab-insight { grid-area: insight; }
.lab-grid.pv-grid { grid-template-areas: 'control viz'; }
.lab-viz-col { grid-area: viz; display: flex; flex-direction: column; gap: 16px; min-width: 0; }

.lab-param { margin-top: 16px; }
.lab-param-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; font-size: 10.5px; color: var(--text-2); margin-bottom: 8px; }
.lab-param-head b { color: var(--cyan); font-weight: 500; font-size: 10.5px; }
.lab-range { width: 100%; height: 4px; accent-color: #22d3ee; cursor: pointer; }
.lab-scale { display: flex; justify-content: space-between; margin-top: 6px; font-size: 8px; color: var(--text-3); font-family: var(--font-mono); }
.lab-scale span.on { color: var(--cyan); }
.lab-seg {
  display: flex; gap: 3px; padding: 3px; border-radius: 9px;
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02);
}
.lab-seg.wrap { flex-wrap: wrap; }
.lab-seg-btn {
  flex: 1; min-width: 0; height: 26px; padding: 0 6px; border: 1px solid transparent; border-radius: 7px;
  background: transparent; color: var(--text-3); font-size: 9.5px; cursor: pointer; white-space: nowrap;
  transition: 0.18s;
}
.lab-seg-btn:hover { color: var(--text-2); background: rgba(255, 255, 255, 0.04); }
.lab-seg-btn.on { color: #9beaf7; background: rgba(34, 211, 238, 0.14); border-color: rgba(34, 211, 238, 0.3); }
.lab-hint {
  display: flex; align-items: flex-start; gap: 6px; margin-top: 16px; padding: 9px 10px;
  border-radius: 9px; border: 1px dashed var(--line); font-size: 9.5px; color: var(--text-3); line-height: 1.65;
}
.lab-hint svg { color: var(--cyan); flex: 0 0 auto; margin-top: 1px; }

.lab-metric-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-top: 14px; }
.lab-metric { padding: 9px 10px; border-radius: 9px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.022); min-width: 0; }
.lab-metric span { display: block; font-size: 8.5px; color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lab-metric b { display: block; font-size: 14px; margin-top: 3px; font-family: var(--font-mono); color: var(--text); }

.lab-strip-label { font-size: 8.5px; color: var(--text-3); margin-top: 14px; margin-bottom: 6px; letter-spacing: 0.06em; }
.lab-strip { display: flex; gap: 2px; height: 18px; }
.lab-strip i { flex: 1; min-width: 2px; border-radius: 2px; }
.lab-strip i.hit, .lab-legend .hit { background: rgba(45, 212, 191, 0.55); }
.lab-strip i.miss, .lab-legend .miss { background: rgba(251, 113, 133, 0.7); }
.lab-legend { display: flex; align-items: center; gap: 6px; margin-top: 6px; font-size: 8.5px; color: var(--text-3); flex-wrap: wrap; }
.lab-legend .hit, .lab-legend .miss { display: inline-block; width: 7px; height: 7px; border-radius: 2px; margin-right: 2px; }
.lab-chart { width: 100%; height: 300px; }
.lab-insight-text { margin: 10px 0 0; font-size: 11px; line-height: 1.9; color: var(--text-2); }
.lab-tip { margin-top: 12px; padding: 9px 10px; border-radius: 9px; border: 1px solid rgba(34, 211, 238, 0.18); background: rgba(34, 211, 238, 0.045); }
.lab-tip b { display: block; font-size: 9px; color: var(--cyan); margin-bottom: 4px; }
.lab-tip span { font-size: 9.5px; color: var(--text-3); line-height: 1.65; }

@media (max-width: 900px) {
  .lab-tabs { flex-wrap: wrap; }
  .lab-tab { flex: 1 1 calc(50% - 5px); }
}
@media (max-width: 1024px) {
  .lab-grid {
    grid-template-columns: 1fr;
    grid-template-areas: 'control' 'viz' 'insight' 'chart';
  }
  .lab-grid.pv-grid { grid-template-areas: 'control' 'viz'; }
  .lab-chart { height: 260px; }
}
@media (max-width: 620px) {
  .lab-tab { flex: 1 1 100%; }
  .lab-banner-meta { margin-left: 0; }
}
</style>
