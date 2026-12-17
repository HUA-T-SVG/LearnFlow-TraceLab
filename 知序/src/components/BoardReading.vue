<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ScanText, ScanLine, LoaderCircle, Copy, Check, Focus } from 'lucide-vue-next'
import { tracelabApi, type Recognition, type TraceLabAsset } from '@/api/tracelab'

const props = defineProps<{asset: TraceLabAsset, info: Recognition}>()
const emit = defineEmits<{changed: [], locate: [index:number]}>()
const busy = ref(false)
let disposed = false
onUnmounted(() => { disposed = true })
const text = computed(() => props.asset.corrected_content || props.info.review_text || props.asset.raw_content)
const reviewCount = computed(() => props.info.regions.filter(r => r.review).length)
const flash = computed(() => props.info.mode === 'ocr_flash')
const labels = {idle:'等待识别', off:'未启用', running:'识别中', failed:'未完成', ready:'已识别'}

async function recognize() {
  if (busy.value) return
  const {asset,info} = props
  busy.value = true
  try {
    const service = flash.value ? 'DeepSeek OCR 和 Flash' : 'DeepSeek OCR'
    const fee = flash.value ? 'Flash 另按用量计费。' : ''
    const retry = info.state === 'failed' ? '上一次请求可能已计费。' : ''
    await ElMessageBox.confirm(
      retry+'将这张图片发送至 '+service+'。OCR 按成功识别页计费，约 0.0015 元/页。'+fee+'请先确认图片不含个人隐私。',
      '确认云端识别', {confirmButtonText:'发送并识别',cancelButtonText:'取消',type:'info'})
    if (disposed || info.ticket !== props.info.ticket || info.state !== props.info.state) return
    await tracelabApi.recognize(asset,info)
    if (!disposed) emit('changed')
  } catch (e) {
    if (!disposed && e instanceof Error) { ElMessage.error(e.message); emit('changed') }
  } finally { busy.value=false }
}

async function copy() {
  try { await navigator.clipboard.writeText(text.value); ElMessage.success('已复制识别文字') }
  catch { ElMessage.info('请选中文字后复制') }
}
</script>

<template>
  <section class="reading">
    <header>
      <b><ScanText :size="17"/> 板书识别</b>
      <span role="status" :class="info.state">
        <LoaderCircle v-if="info.state==='running'" class="spin" :size="14"/>
        <Check v-if="info.state==='ready'" :size="14"/>
        {{ labels[info.state] }}
      </span>
    </header>
    <p v-if="info.note" class="message">{{ info.note }}</p>
    <p v-if="info.state==='running'">正在处理图片，你可以继续查看其他实验。结果会自动更新。</p>
    <template v-if="info.state==='idle' || info.state==='failed'">
      <p>使用 DeepSeek {{ flash ? 'OCR + Flash' : 'OCR' }} 提取板书文字和公式。原图与手动标记都会保留。</p>
      <button class="btn-primary" :disabled="busy" @click="recognize">
        <ScanLine :size="15"/>{{ info.state==='failed' ? '重试识别' : '识别这张图片' }}
      </button>
    </template>
    <template v-if="text">
      <div class="line">
        <span>{{ asset.corrected_content ? '人工确认稿' : info.review_text ? 'Flash 复核稿 · 请对照原图' : 'OCR 文字 · 请对照原图' }}</span>
        <button class="copy" @click="copy"><Copy :size="13"/>复制</button>
      </div>
      <div class="transcription">{{ text }}</div>
      <details v-if="asset.corrected_content && info.review_text">
        <summary>查看 Flash 复核稿</summary><div class="transcription">{{ info.review_text }}</div>
      </details>
      <details v-if="(asset.corrected_content || info.review_text) && asset.raw_content">
        <summary>查看 OCR 原文</summary><div class="transcription">{{ asset.raw_content }}</div>
      </details>
      <div v-if="info.regions.length" class="locations">
        <div class="line"><b>原图定位</b><span v-if="reviewCount" class="pending">{{ reviewCount }} 处待核对</span></div>
        <button v-for="(r,i) in info.regions" :key="i" class="region" :class="{pending:r.review}"
          :title="r.text" @click="emit('locate',i)">
          <small>{{ i+1 }}</small><span>{{ r.text }}</span><small v-if="r.review">待核对</small><Focus :size="15"/>
        </button>
      </div>
      <p v-if="info.cached || info.pages" class="usage">
        {{ info.cached ? '已复用本项目的识别结果' : 'DeepSeek OCR · '+info.pages+' 页' }}
        <span v-if="info.tokens!=null"> · Flash {{ info.tokens }} tokens</span>
      </p>
    </template>
  </section>
</template>

<style scoped>
.reading{margin:16px 0 24px;min-width:0;overflow-wrap:anywhere;font-size:13px}
header,.line,.region,.copy,header b,header span{display:flex;align-items:center;gap:7px}
header,.line{justify-content:space-between}
header{padding:12px 0;border-block:1px solid var(--line);font-size:14px}
header b,.copy,.region svg,.running{color:var(--cyan)}
header span,.line,.usage,summary{font-size:12px;color:var(--text-2)}
p{line-height:1.7;color:var(--text-2);margin:12px 0}
.failed,.pending,.message{color:var(--amber,#ffb567)}
.off + .message{color:var(--text-2)}
.ready{color:#52dac5}
.line{margin:14px 0 8px}
.copy,.region{background:transparent;border:none;cursor:pointer}
.transcription{white-space:pre-wrap;user-select:text;background:#091425;border-left:2px solid var(--cyan);padding:14px 16px;line-height:1.85;max-height:360px;overflow:auto;font-family:var(--font-mono)}
.locations{max-height:300px;overflow:auto}
.region{width:100%;color:var(--text);border-top:1px solid var(--line);text-align:left;padding:11px 5px;gap:10px}
.region.pending{color:#ffb567}
.region:hover,.region:focus-visible{background:#25dbe511}
.region span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.region small{font:12px var(--font-mono)}
summary{cursor:pointer;margin:10px 0}
.spin{animation:spin 1.4s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){.spin{animation:none}}
</style>
