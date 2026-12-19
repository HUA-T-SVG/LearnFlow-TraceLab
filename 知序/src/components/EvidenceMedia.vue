<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Activity, Maximize2 } from 'lucide-vue-next'
import { assetUrl, type EvidenceMark, type TraceLabAsset } from '@/api/tracelab'

const props = defineProps<{asset:TraceLabAsset; mark?:EvidenceMark; editable:boolean}>()
const emit = defineEmits<{save:[mark:EvidenceMark], playback:[ms:number,playing:boolean]}>()
const open = ref(false)
const focus = ref<number>()
const regions = computed(() => (props.asset.recognition?.regions || []).map((r,index) => ({
  ...r, index, style: {left:r.x*100+'%', top:r.y*100+'%', width:r.w*100+'%',height:r.h*100+'%'}
})).filter(r => r.review || r.index === focus.value))
function showRegion(index:number) {
  focus.value = index
  open.value = true
}
defineExpose({showRegion, playAt, pause})
const audio = ref<HTMLAudioElement>()
function updateAudio() {
  const player=audio.value
  if (player) emit('playback', Math.round(player.currentTime*1000), !player.paused)
}
function pause(){ audio.value?.pause() }
async function playAt(ms:number) {
  const player=audio.value
  if (!player) return
  try {
    player.currentTime=ms/1000
    await player.play()
    updateAudio()
  } catch (error) {
    if (player===audio.value && (error as Error).name!=='AbortError') ElMessage.warning('请在原音播放器中手动播放')
  }
}
onBeforeUnmount(pause)
const url = computed(() => assetUrl(props.asset.playback_url || props.asset.file_url))
const seconds = computed(() => props.mark && 'seconds' in props.mark ? props.mark.seconds : undefined)
const box = computed(() => props.mark && 'box' in props.mark ? props.mark.box : undefined)
type Rect = [number,number,number,number]
const draft = ref<Rect>()
let start: {id:number;x:number;y:number} | undefined
function frame(b:Rect) {
  return {left:b[0]*100+'%', top:b[1]*100+'%',width:(b[2]-b[0])*100+'%',height:(b[3]-b[1])*100+'%'}
}
function point(e:PointerEvent) {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const clamp = (v:number) => Math.max(0, Math.min(1, v))
  return {x:clamp((e.clientX-rect.left)/rect.width),y:clamp((e.clientY-rect.top)/rect.height)}
}
function begin(e:PointerEvent) {
  if (!props.editable || !e.isPrimary || e.button!==0) return
  const surface = e.currentTarget as HTMLElement
  surface.setPointerCapture(e.pointerId)
  start={id:e.pointerId,...point(e)}
  draft.value=undefined
}
function drag(e:PointerEvent) {
  if (!start || start.id!==e.pointerId) return
  const {x,y}=point(e)
  const a=start
  draft.value = Math.abs(x-a.x)<.01 || Math.abs(y-a.y)<.01 ? undefined :
    [Math.min(x,a.x),Math.min(y,a.y),Math.max(x,a.x),Math.max(y,a.y)]
  if (e.type==='pointerup') start=undefined
}
function cancel(){start=undefined;draft.value=undefined}
function saveBox(){
  if (draft.value) emit('save',{box:draft.value})
  open.value=false
}
function seek(){
  if(audio.value && seconds.value!==undefined) audio.value.currentTime=seconds.value
}
function markTime(){
  if(audio.value) emit('save',{seconds:Math.round(audio.value.currentTime*100)/100})
}
</script>
<template>
  <div v-if="asset.asset_type==='audio_clip'" class="audio">
    <Activity :size="32"/>
    <span>录音时间戳 {{ asset.audio_timestamp_sec }} 秒</span>
    <audio ref="audio" :src="url" controls preload="metadata" @timeupdate="updateAudio"
      @play="updateAudio" @pause="updateAudio" @seeked="updateAudio" @ended="updateAudio"/>
    <a v-if="asset.playback_url" :href="assetUrl(asset.file_url)" target="_blank" rel="noreferrer">打开 AAC 原音</a>
    <button v-if="seconds!==undefined" class="jump" @click="seek">定位到 {{ seconds }} 秒</button>
    <button v-if="editable" @click="markTime">关联当前播放位置</button>
  </div>
  <template v-else>
    <button class="photo" aria-label="放大原图" @click="open=true">
      <span class="surface"><img :src="url" alt="原始素材"/>
        <span v-for="r in regions" :key="r.index" class="ocr-box" :style="r.style" />
        <i v-if="box" :style="frame(box)"/></span>
      <Maximize2 :size="26"/>
    </button>
    <button v-if="editable" class="edit" @click="open=true">{{ box?'调整高亮区域':'框选板书重点' }}</button>
    <el-dialog v-model="open" title="查看原图" width="min(94vw, 980px)" top="5vh" append-to-body destroy-on-close @close="cancel(); focus=undefined">
      <p v-if="editable">在图上拖动框选，再保存到当前记录。</p>
      <p v-if="regions.length" class="review-note">橙色虚线为待核对区域<span v-if="focus!==undefined">，青色实线为当前选区</span></p>
      <div class="surface large" :class="{draw:editable}" @pointerdown="begin" @pointermove="drag" @pointerup="drag" @pointercancel="cancel">
        <img :src="url" draggable="false" alt="课堂原图"/>
        <span v-for="r in regions" :key="r.index" class="ocr-box" :class="{focused:r.index===focus}" :style="r.style"/>
        <i v-if="draft || box" :style="frame((draft || box)!)"/>
      </div>
      <template #footer><button v-if="editable" class="btn-primary" :disabled="!draft" @click="saveBox">保存并关联</button></template>
    </el-dialog>
  </template>
</template>
<style scoped>
.photo,.audio {display:flex;background:#050b16;color:var(--cyan);width:100%;border:1px solid var(--line-strong);border-radius:12px;overflow:hidden;position:relative;align-items:center;justify-content:center;padding:0}
.photo {cursor:zoom-in}
.surface{position:relative;display:block;width:fit-content;max-width:100%;margin:auto}
.surface img{display:block;max-width:100%;max-height:290px}
.surface.large img{max-height:62vh}
.ocr-box {position:absolute;box-sizing:border-box;border:2px dashed #ff9843;background:#ff98431a;pointer-events:none}
.ocr-box.focused {border:3px solid #24dbe5;background:#24dbe51c;box-shadow:0 0 0 1px #065571}
.review-note {font-size:13px;margin:0 0 12px}
.draw{touch-action:none;cursor:crosshair;user-select:none}
.surface i{position:absolute;border:2px dashed #ffdb61;background:#ffc24420;pointer-events:none;box-shadow:0 0 0 1px #684a12}
.photo :deep(svg){position:absolute;right:8px;bottom:8px;padding:5px;border-radius:6px;background:#050912cc}
.audio {padding:20px 10px;flex-direction:column;gap:10px}
audio {width:100%;min-width:0}
.edit,.audio button{font-size:12px;background:transparent;border:0;color:var(--cyan);cursor:pointer;padding:6px 0}
</style>
