<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight, CheckCircle2, ShieldCheck, Sparkles, GitBranch, BookOpen,
  Lightbulb, Target, X, RotateCcw, Brain
} from 'lucide-vue-next'
import { useAppStore } from '@/stores/app'
import { diagnosePrerequisites } from '@/engine/diagnose'
import { getRemedy } from '@/data/remedy'
import { masteryColor } from '@/engine/localAi'
import { pct } from '@/utils/format'

const props = defineProps<{
  modelValue: boolean
  targetKpId: string
  retestable?: boolean
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'retest'): void
}>()

const store = useAppStore()
const router = useRouter()

const picked = ref<number | null>(null)
const done = ref(false)

const diagnosis = computed(() => diagnosePrerequisites(
  props.targetKpId,
  store.db.kps,
  store.db.edges,
  store.db.attempts
))
const root = computed(() => diagnosis.value?.root || null)
const chain = computed(() => diagnosis.value?.chain || [])
const remedy = computed(() => getRemedy(root.value?.kp || diagnosis.value?.target || store.leaves[0]))
const check = computed(() => remedy.value.check)
const isCorrectPick = computed(() => picked.value !== null && check.value && picked.value === check.value.answer)

function reset() {
  picked.value = null
  done.value = false
}

watch(() => props.modelValue, v => { if (v) reset() })
watch(() => props.targetKpId, reset)

function pick(i: number) {
  if (done.value || !check.value) return
  picked.value = i
  if (i === check.value.answer) {
    done.value = true
    if (root.value) store.updateMastery(root.value.kp.id, 82)
  }
}

function markRead() {
  done.value = true
}

function retest() {
  emit('update:modelValue', false)
  emit('retest')
}

function goTutor() {
  emit('update:modelValue', false)
  const id = root.value?.kp.id || props.targetKpId
  router.push({ path: '/tutor', query: { kp: id } })
}
</script>

<template>
  <el-drawer
    :model-value="modelValue" title="前置知识诊断" size="540px" append-to-body
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="diagnosis" class="dx">
      <div class="dx-hero">
        <div class="dh-col">
          <div class="dh-label">表面错因</div>
          <div class="dh-name">{{ diagnosis.target.name }}</div>
          <div class="dh-sub">掌握度 {{ pct(diagnosis.target.mastery) }}</div>
        </div>
        <div class="dh-arrow"><ArrowRight :size="16" /></div>
        <div class="dh-col root">
          <div class="dh-label">{{ diagnosis.root ? (diagnosis.rootIsGap ? '真正缺口' : '最薄弱前置') : '真正缺口' }}</div>
          <div class="dh-name">{{ root?.kp.name || diagnosis.target.name }}</div>
          <div class="dh-sub">
            <template v-if="root">前置链第 {{ root.depth }} 层 · {{ pct(root.kp.mastery) }}</template>
            <template v-else>基础节点 · 无前置依赖</template>
          </div>
        </div>
      </div>

      <div class="dx-meta">
        <span class="chip rose"><GitBranch :size="11" /> 沿前置依赖回溯</span>
        <span class="chip">置信度 {{ diagnosis.confidence }}%</span>
        <span class="chip cyan">{{ Math.max(0, chain.length - 1) }} 层依赖</span>
      </div>

      <div v-if="chain.length > 1" class="dx-section">
        <div class="dx-sec-title"><GitBranch :size="13" /> 前置依赖链</div>
        <div class="chain">
          <div
            v-for="(k, i) in chain" :key="k.id" class="chain-item"
            :class="{ root: i === 0, target: i === chain.length - 1 }"
          >
            <div class="ci-rail">
              <span class="ci-dot" :style="{ background: masteryColor(k.mastery) }" />
              <span v-if="i < chain.length - 1" class="ci-line" />
            </div>
            <div class="ci-body">
              <div class="ci-top">
                <span class="ci-name">{{ k.name }}</span>
                <span class="mono ci-v">{{ pct(k.mastery) }}</span>
              </div>
              <div class="bar"><i :style="{ width: `${k.mastery * 100}%`, background: masteryColor(k.mastery) }" /></div>
              <div class="ci-tag">
                <template v-if="i === 0">{{ diagnosis.rootIsGap ? '根因 · 最早断裂' : '最薄弱前置' }}</template>
                <template v-else-if="i === chain.length - 1">当前错题</template>
                <template v-else>前置依赖</template>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="dx-narrative">
        <Sparkles :size="13" />
        <p>{{ diagnosis.narrative }}</p>
      </div>

      <div class="dx-section remedy">
        <div class="dx-sec-title">
          <BookOpen :size="13" /> 3 分钟补课 · {{ root?.kp.name || diagnosis.target.name }}
          <span class="chip mint" style="margin-left: auto">MICRO LESSON</span>
        </div>

        <div class="remedy-def">{{ remedy.definition }}</div>

        <div class="remedy-points">
          <div v-for="(p, i) in remedy.points" :key="i" class="rp-item">
            <span class="rp-n mono">{{ String(i + 1).padStart(2, '0') }}</span>
            <div>
              <div class="rp-t">{{ p.title }}</div>
              <div class="rp-d">{{ p.desc }}</div>
            </div>
          </div>
        </div>

        <div v-if="check && !done" class="check">
          <div class="check-head"><Lightbulb :size="12" /> 30 秒自检</div>
          <div class="check-stem">{{ check.stem }}</div>
          <div class="check-options">
            <button
              v-for="(o, i) in check.options" :key="i" class="check-opt"
              :class="{
                right: done && i === check.answer,
                wrong: picked === i && i !== check.answer
              }"
              @click="pick(i)"
            >
              <span class="co-label">{{ String.fromCharCode(65 + i) }}</span>
              <span class="co-text">{{ o }}</span>
              <CheckCircle2 v-if="done && i === check.answer" :size="14" class="co-ic ok" />
              <X v-else-if="picked === i && i !== check.answer" :size="14" class="co-ic bad" />
            </button>
          </div>
          <div v-if="picked !== null" class="check-explain" :class="isCorrectPick ? 'ok' : 'bad'">
            {{ isCorrectPick ? `正确。${check.explain}` : '还不对。回到上面的定义，再检查一次边界条件。' }}
            <button v-if="!isCorrectPick" class="retry-pick" @click="reset">
              <RotateCcw :size="10" /> 重新选择
            </button>
          </div>
        </div>

        <div v-else-if="done" class="remedy-done">
          <CheckCircle2 :size="16" />
          <div>
            <div class="rd-t">补课完成，已回写掌握度</div>
            <div class="rd-d">现在带着这个概念，回到原题重新讲一遍思路。</div>
          </div>
        </div>

        <div v-else class="remedy-read">
          <button class="btn-ghost" @click="markRead"><BookOpen :size="13" /> 我已读完这段补课</button>
        </div>
      </div>

      <div class="dx-note">
        <ShieldCheck :size="12" />
        诊断基于知识图谱前置依赖、当前掌握度与历史作答记录，不会改动已有学习数据。
      </div>
    </div>

    <div v-else class="empty-hint">暂无可诊断的知识点</div>

    <template #footer>
      <div class="dx-footer">
        <span class="df-hint"><Brain :size="12" /> 教，而不是替</span>
        <button
          v-if="retestable" class="btn-primary" :disabled="!done"
          @click="retest"
        >
          回到原题，再考一次 <ArrowRight :size="14" />
        </button>
        <button v-else class="btn-ghost" @click="goTutor">
          <Target :size="13" /> 去私教深讲
        </button>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped>
.dx { display: flex; flex-direction: column; gap: 16px; }
.dx-hero {
  display: flex; align-items: stretch; gap: 10px; padding: 15px;
  border-radius: 14px; border: 1px solid rgba(251, 113, 133, 0.26);
  background:
    radial-gradient(400px 120px at 100% 0%, rgba(251, 113, 133, 0.1), transparent 65%),
    rgba(251, 113, 133, 0.04);
}
.dh-col { flex: 1; min-width: 0; }
.dh-label { font-size: 9px; letter-spacing: 0.12em; color: var(--text-3); text-transform: uppercase; }
.dh-name { font-size: 14px; font-weight: 650; color: #eaf4ff; margin-top: 6px; line-height: 1.45; }
.dh-sub { font-size: 9.5px; color: var(--text-3); margin-top: 5px; }
.dh-col.root .dh-name { color: #ffb8c4; }
.dh-arrow { display: flex; align-items: center; color: var(--text-3); flex: 0 0 auto; }
.dx-meta { display: flex; gap: 6px; flex-wrap: wrap; margin-top: -4px; }
.dx-meta .chip { font-size: 9px; padding: 2px 8px; }

.dx-section { display: flex; flex-direction: column; }
.dx-sec-title {
  display: flex; align-items: center; gap: 6px; font-size: 11px; color: var(--text-2);
  letter-spacing: 0.04em; margin-bottom: 10px;
}
.dx-sec-title svg { color: var(--cyan); }

.chain { display: flex; flex-direction: column; }
.chain-item { display: grid; grid-template-columns: 22px 1fr; gap: 9px; }
.ci-rail { display: flex; flex-direction: column; align-items: center; }
.ci-dot { width: 9px; height: 9px; border-radius: 50%; margin-top: 5px; box-shadow: 0 0 10px rgba(34, 211, 238, 0.3); flex: 0 0 auto; }
.ci-line { width: 1px; flex: 1; margin: 4px 0; background: linear-gradient(180deg, rgba(34, 211, 238, 0.35), rgba(34, 211, 238, 0.06)); }
.ci-body { padding-bottom: 13px; }
.ci-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.ci-name { font-size: 12px; color: var(--text-2); }
.chain-item.root .ci-name { color: #ffb8c4; font-weight: 600; }
.chain-item.target .ci-name { color: #9beaf7; }
.ci-v { font-size: 10px; color: var(--text-3); }
.ci-body .bar { height: 4px; margin-top: 6px; }
.ci-tag { font-size: 8.5px; color: var(--text-3); margin-top: 5px; }
.chain-item.root .ci-tag { color: #ffb8c4; }

.dx-narrative {
  display: flex; gap: 9px; padding: 12px 13px; border-radius: 12px;
  border: 1px solid rgba(139, 92, 246, 0.24); background: rgba(139, 92, 246, 0.07);
}
.dx-narrative svg { color: #c4b5fd; flex: 0 0 auto; margin-top: 2px; }
.dx-narrative p { margin: 0; font-size: 11.5px; line-height: 1.85; color: #d8d0f8; }

.remedy {
  padding: 15px; border-radius: 14px; border: 1px solid rgba(45, 212, 191, 0.2);
  background: rgba(45, 212, 191, 0.035);
}
.remedy .dx-sec-title { margin-bottom: 12px; }
.remedy .dx-sec-title svg { color: var(--mint); }
.remedy-def { font-size: 12px; line-height: 1.85; color: #c8fff5; padding: 11px 12px; border-radius: 10px; background: rgba(45, 212, 191, 0.08); border: 1px dashed rgba(45, 212, 191, 0.25); }
.remedy-points { display: flex; flex-direction: column; gap: 11px; margin-top: 14px; }
.rp-item { display: flex; gap: 9px; }
.rp-n { width: 20px; height: 20px; flex: 0 0 auto; border-radius: 6px; display: grid; place-items: center; font-size: 8px; color: var(--cyan); background: rgba(34, 211, 238, 0.09); border: 1px solid rgba(34, 211, 238, 0.2); }
.rp-t { font-size: 11.5px; color: var(--text); font-weight: 550; }
.rp-d { font-size: 10.5px; line-height: 1.7; color: var(--text-3); margin-top: 3px; }

.check { margin-top: 15px; padding-top: 13px; border-top: 1px dashed rgba(45, 212, 191, 0.22); }
.check-head { display: flex; align-items: center; gap: 5px; font-size: 9px; letter-spacing: 0.1em; color: var(--amber); text-transform: uppercase; }
.check-stem { font-size: 12px; color: var(--text); line-height: 1.7; margin: 9px 0 10px; }
.check-options { display: flex; flex-direction: column; gap: 6px; }
.check-opt {
  display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 9px;
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025); color: var(--text-2);
  font-size: 11px; cursor: pointer; text-align: left; transition: 0.18s;
}
.check-opt:hover { border-color: var(--line-strong); }
.check-opt.right { border-color: rgba(45, 212, 191, 0.45); background: rgba(45, 212, 191, 0.08); color: #9df3e7; }
.check-opt.wrong { border-color: rgba(251, 113, 133, 0.45); background: rgba(251, 113, 133, 0.07); color: #ffb8c4; }
.co-label { width: 20px; height: 20px; flex: 0 0 auto; border-radius: 6px; display: grid; place-items: center; font-family: var(--font-mono); font-size: 9px; border: 1px solid var(--line); }
.co-text { flex: 1; line-height: 1.5; }
.co-ic.ok { color: var(--mint); }
.co-ic.bad { color: var(--rose); }
.check-explain { margin-top: 9px; padding: 9px 11px; border-radius: 9px; font-size: 10.5px; line-height: 1.7; }
.check-explain.ok { color: #9df3e7; background: rgba(45, 212, 191, 0.07); border: 1px solid rgba(45, 212, 191, 0.2); }
.check-explain.bad { color: #ffb8c4; background: rgba(251, 113, 133, 0.06); border: 1px solid rgba(251, 113, 133, 0.2); }
.retry-pick { display: inline-flex; align-items: center; gap: 3px; margin-left: 8px; border: none; background: transparent; color: var(--cyan); font-size: 10px; cursor: pointer; }
.remedy-done { display: flex; gap: 9px; align-items: flex-start; margin-top: 14px; padding: 11px 12px; border-radius: 10px; background: rgba(45, 212, 191, 0.1); border: 1px solid rgba(45, 212, 191, 0.3); color: var(--mint); }
.rd-t { font-size: 11.5px; font-weight: 600; color: #c8fff5; }
.rd-d { font-size: 10px; color: var(--text-3); margin-top: 3px; line-height: 1.6; }
.remedy-read { margin-top: 14px; }
.remedy-read .btn-ghost { width: 100%; justify-content: center; height: 34px; font-size: 11px; }

.dx-note { display: flex; align-items: flex-start; gap: 6px; font-size: 9px; color: var(--text-3); line-height: 1.65; }
.dx-note svg { color: var(--mint); flex: 0 0 auto; margin-top: 1px; }

.dx-footer { display: flex; align-items: center; gap: 10px; width: 100%; }
.df-hint { display: inline-flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--text-3); }
.df-hint svg { color: var(--violet); }
.dx-footer .btn-primary { margin-left: auto; }
.dx-footer .btn-ghost { margin-left: auto; }
</style>
