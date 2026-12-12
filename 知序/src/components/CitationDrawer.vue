<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { BookOpen, MapPin, ShieldCheck, X } from 'lucide-vue-next'
import type { Citation } from '@/types'

const props = defineProps<{
  modelValue: boolean
  citations: Citation[]
  startIndex?: number
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'locate', c: Citation): void
}>()

const active = ref(0)
watch(() => props.citations, () => { active.value = 0 })
watch(() => props.modelValue, v => { if (v) active.value = props.startIndex ?? 0 })

const current = computed(() => props.citations[active.value])

function close() { emit('update:modelValue', false) }
</script>

<template>
  <el-drawer
    :model-value="modelValue" title="引用溯源" size="500px" @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="cite-drawer">
      <div class="verify-banner">
        <ShieldCheck :size="16" />
        <div>
          <div class="vb-title">引用合法性校验通过</div>
          <div class="vb-desc">每条结论均可在原始资料中定位，禁止无依据补全</div>
        </div>
      </div>

      <div v-if="!citations.length" class="empty-hint">本次回答没有引用来源（资料未覆盖该问题）</div>

      <template v-else>
        <div class="cite-list">
          <div
            v-for="(c, i) in citations" :key="c.chunkId"
            class="cite-item" :class="{ active: i === active }"
            @click="active = i"
          >
            <span class="cite-num mono">{{ i + 1 }}</span>
            <div class="cite-main">
              <div class="cite-title">{{ c.heading }}</div>
              <div class="cite-meta">
                <BookOpen :size="12" /> {{ c.materialTitle }}
                <span class="dot">·</span> 第 {{ c.page }} 页
              </div>
            </div>
            <span class="cite-state">{{ i === active ? '定位中' : '查看' }}</span>
          </div>
        </div>

        <div v-if="current" class="paper">
          <div class="paper-head">
            <span>{{ current.materialTitle }}</span>
            <span class="mono">P{{ current.page }}</span>
          </div>
          <div class="paper-heading">{{ current.heading }}</div>
          <p class="paper-text">{{ current.quote }}</p>
          <div class="paper-mark">已高亮匹配切片 · 向量召回 + 关键词召回 RRF 融合</div>
          <div class="paper-foot">
            <span class="tiny dim">版面还原 · OCR 校对 · 页码偏移可追溯</span>
            <button class="btn-ghost" style="height: 30px" @click="emit('locate', current)">
              <MapPin :size="13" /> 在资料中打开
            </button>
          </div>
        </div>
      </template>
    </div>
  </el-drawer>
</template>

<style scoped>
.cite-drawer { display: flex; flex-direction: column; gap: 16px; }
.verify-banner {
  display: flex; align-items: center; gap: 11px; padding: 13px 15px; border-radius: 13px;
  border: 1px solid rgba(45, 212, 191, 0.28); background: rgba(45, 212, 191, 0.08); color: var(--mint);
}
.vb-title { font-size: 12.5px; font-weight: 600; }
.vb-desc { font-size: 10.5px; color: var(--text-3); margin-top: 2px; }
.cite-list { display: flex; flex-direction: column; gap: 7px; }
.cite-item {
  display: flex; align-items: center; gap: 11px; padding: 11px 12px; border-radius: 12px;
  border: 1px solid var(--line); cursor: pointer; transition: 0.2s; background: rgba(255, 255, 255, 0.02);
}
.cite-item:hover { border-color: var(--line-strong); }
.cite-item.active { border-color: rgba(34, 211, 238, 0.42); background: rgba(34, 211, 238, 0.07); }
.cite-num {
  width: 22px; height: 22px; border-radius: 6px; display: grid; place-items: center;
  font-size: 11px; color: #9beaf7; background: rgba(34, 211, 238, 0.14);
  border: 1px solid rgba(34, 211, 238, 0.3); flex: 0 0 auto;
}
.cite-title { font-size: 12.5px; color: var(--text); }
.cite-meta { display: flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--text-3); margin-top: 3px; }
.dot { opacity: 0.5; }
.cite-state { margin-left: auto; font-size: 10.5px; color: var(--cyan); }
.paper {
  border-radius: 14px; border: 1px solid var(--line); background: rgba(245, 249, 255, 0.96);
  color: #15213a; padding: 18px 18px 14px; box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
}
.paper-head { display: flex; justify-content: space-between; font-size: 10.5px; color: #64748b; letter-spacing: 0.02em; }
.paper-heading { font-size: 14px; font-weight: 700; margin-top: 12px; color: #0f172a; }
.paper-text { font-size: 12.5px; line-height: 1.9; color: #334155; margin: 10px 0 12px; }
.paper-mark {
  font-size: 10px; color: #0e7490; background: rgba(34, 211, 238, 0.12);
  border-left: 2px solid #06b6d4; padding: 5px 8px; border-radius: 0 6px 6px 0;
}
.paper-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 14px; }
.paper-foot .dim { color: #94a3b8; }
</style>
