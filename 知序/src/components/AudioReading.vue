<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { AudioLines, Copy, Pause, Play, Search } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'
import { tracelabApi, type AudioTranscript, type TraceLabAsset } from '@/api/tracelab'

const props=defineProps<{asset:TraceLabAsset, info:AudioTranscript, position:number, playing:boolean}>()
const emit=defineEmits<{changed:[],play:[ms:number],pause:[]}>()
const busy=ref(false)
const query=ref('')
let disposed=false
onUnmounted(()=>{ disposed=true })
const states={off:'未启用',idle:'等待确认',running:'转写中',failed:'已暂停',ready:'转写完成'}
const rows=computed(()=>props.info.segments.filter(s=>s.text.toLowerCase().includes(query.value.trim().toLowerCase())))
const completed=computed(()=>props.info.segments.at(-1)?.end_ms || 0)
const fullText=computed(()=>props.asset.corrected_content || props.asset.raw_content)
function clock(ms:number) {
  const s=Math.floor(ms/1000)
  return [Math.floor(s/60),s%60].map(n=>String(n).padStart(2,'0')).join(':')
}
function active(s:AudioTranscript['segments'][number]){
  return props.position>=s.start_ms && props.position<s.end_ms
}
async function start(){
  if(busy.value) return
  const {asset,info}=props
  busy.value=true
  try {
    const resume=info.state==='failed'?'将从未完成的片段继续。上次中断的片段可能已计费。':''
    await ElMessageBox.confirm(resume+'录音将在本机分段后发送给 DeepSeek，按音频时长计费。请确认已获录音参与者同意，并且内容可以上传。',
      '确认云端转写',{confirmButtonText:'发送并转写',cancelButtonText:'取消',type:'info'})
    if(disposed || props.info.ticket!==info.ticket || props.info.state!==info.state) return
    await tracelabApi.transcribe(asset,info.ticket)
    if(!disposed) emit('changed')
  } catch(e) {
    if(!disposed && e instanceof Error) { ElMessage.error(e.message); emit('changed') }
  } finally { busy.value=false }
}
async function copy(){
  try { await navigator.clipboard.writeText(fullText.value); ElMessage.success('已复制转写稿') }
  catch { ElMessage.info('请展开全文后手动复制') }
}
</script>
<template>
  <section class="transcript">
    <header><b><AudioLines :size="17"/>录音转写</b><span role="status">{{ states[info.state] }}</span></header>
    <p v-if="info.note" :class="{warn:info.state==='failed'}">{{ info.note }}</p>
    <template v-if="info.state==='idle' || info.state==='failed'">
      <p v-if="info.state==='idle'">生成带时间的分段文字，点击片段就能从原音对应位置回听。</p>
      <button class="btn-primary" :disabled="busy" @click="start">
        {{ info.state==='failed' ? (completed ? '继续转写' : '重试转写') : '转写这段录音' }}
      </button>
    </template>
    <div v-if="info.state==='running'" class="progress">
      <p v-if="info.duration_ms">已转写 {{ clock(completed) }} / {{ clock(info.duration_ms) }}</p>
      <p v-else>正在本地准备录音，可以继续查看其他实验。</p>
      <progress v-if="info.duration_ms" :value="completed" :max="info.duration_ms" aria-label="转写进度"/>
    </div>
    <p v-if="info.cached">已复用本项目的转写稿</p>
    <div v-if="info.segments.length">
      <div class="meta">
        <span>{{ info.segments.length }} 段 · {{ clock(info.duration_ms) }}</span>
        <button v-if="fullText" class="copy" @click="copy"><Copy :size="13"/>复制全文</button>
      </div>
      <label class="search"><Search :size="15"/><input v-model="query" type="search" aria-label="搜索转写内容" placeholder="搜索转写内容"/></label>
      <p>点击文字从片段起点播放。时间从这条录音的开头算起。</p>
      <div class="segments">
        <button v-for="s in rows" :key="s.start_ms" class="segment" :class="{current:active(s)}"
          :aria-current="active(s) ? 'true' : undefined"
          @click="active(s) && playing ? emit('pause') : emit('play',s.start_ms)">
          <span><component :is="active(s) && playing ? Pause : Play" :size="14"/>
            {{ clock(s.start_ms) }} – {{ clock(s.end_ms) }}
            <small v-if="active(s)">{{ playing ? '播放中' : '已暂停' }}</small>
          </span>
          {{ s.text || '该段未识别到文字，可点击回听' }}
        </button>
        <p v-if="!rows.length">没有匹配的片段</p>
      </div>
    </div>
    <details v-if="fullText" :open="!info.segments.length || !!asset.corrected_content">
      <summary>{{ asset.corrected_content ? '人工确认稿' : '查看全文' }}</summary>
      <p class="full">{{ fullText }}</p>
    </details>
  </section>
</template>
<style scoped>
.transcript{margin:16px 0 24px;font-size:13px;color:var(--text-2);min-width:0}
header,.meta,header b,.copy,.segment span,.search{display:flex;align-items:center;gap:8px}
header,.meta{justify-content:space-between}
header{border-block:1px solid var(--line);padding:12px 0}
header b{font-size:14px;color:var(--cyan)}
p{line-height:1.7;margin:10px 0;overflow-wrap:anywhere}
progress{accent-color:var(--cyan);display:block;width:100%;height:6px}
.warn{color:#ffb567}
.meta{margin:14px 0 10px}
.copy,.segment{border:0;background:none;color:var(--cyan);cursor:pointer}
.search{border:1px solid var(--line-strong);border-radius:8px;padding:8px 10px}
.search:focus-within{border-color:var(--cyan)}
input{min-width:0;flex:1;background:none;outline:none;color:var(--text);border:0;font:inherit}
.segments{max-height:min(46vh,470px);overflow:auto}
.segment{display:block;text-align:left;width:100%;padding:12px 10px;line-height:1.75;border-top:1px solid var(--line);color:var(--text);overflow-wrap:anywhere;font-size:14px}
.segment span{color:var(--cyan);margin-bottom:4px;font:12px var(--font-mono)}
.segment.current{background:#1dcbd514;box-shadow:inset 2px 0 var(--cyan)}
.segment:hover,.segment:focus-visible{background:#1dcbd51e}
summary{margin-top:14px;cursor:pointer}
.full{white-space:pre-wrap;color:var(--text);user-select:text}
</style>
