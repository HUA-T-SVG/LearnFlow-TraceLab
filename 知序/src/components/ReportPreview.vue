<script setup lang="ts">
import { computed } from 'vue'
import { Download, Printer } from 'lucide-vue-next'
const props = defineProps<{markdown:string; project:string}>()
defineEmits<{close:[]}>()
function download() {
  const href = URL.createObjectURL(new Blob([props.markdown],{type:'text/markdown;charset=utf-8'}))
  const anchor = document.createElement('a')
  anchor.href = href
  anchor.download = 'TraceLab-'+props.project+'.md'
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(href), 10000)
}
function printReport() { window.print() }
// 仅解析服务端生成的标题、围栏和段落。所有用户内容都用文本插值。
const blocks = computed(() => {
  const result: {tag:string; text:string}[] = []
  let fence = ''
  for (const line of props.markdown.split('\n')) {
    if (fence) {
      if (line === fence) fence = ''
      else result[result.length-1].text += line+'\n'
      continue
    }
    const marker = line.match(/^(~{3,})(?:python)?$/)
    if (marker) { fence=marker[1];result.push({tag:'pre',text:''}); continue }
    if (!line) continue
    const heading = line.match(/^(#{1,3}) /)
    result.push({tag:heading ? 'h'+heading[1].length : 'p',text:line.slice(heading?.[0].length || 0).replace(/\\(.)/g,'$1')})
  }
  return result
})
</script>
<template>
  <el-dialog :model-value="true" append-to-body width="min(900px,94vw)" top="5vh" title="实验报告预览" @close="$emit('close')">
    <article class="report-paper"><component v-for="(b,i) in blocks" :is="b.tag" :key="i">{{ b.text }}</component></article>
    <template #footer>
      <div class="report-actions"><button class="btn-ghost" @click="printReport"><Printer :size="14"/> 打印 / 保存 PDF</button>
        <button class="btn-primary" @click="download"><Download :size="14"/> 下载 Markdown</button></div>
    </template>
  </el-dialog>
  <Teleport to="body">
    <article class="report-paper paper-print"><component v-for="(b,i) in blocks" :is="b.tag" :key="i">{{ b.text }}</component></article>
  </Teleport>
</template>
<style>
.report-paper {background:white;color:#14243f;line-height:1.7;padding:4%;max-height:62vh;overflow:auto;overflow-wrap:anywhere;font-size:14px}
.report-paper h1{font-size:24px;color:#174879;margin:0}
.report-paper h2{font-size:18px}
.report-paper h3{font-size:15px;border-top:1px solid #b8c5d8;padding-top:15px;margin-top:24px;color:#176669;break-after:avoid}
.report-paper pre{padding:10px 14px;white-space:pre-wrap;background:#eef4fa;font-size:12px}
.report-actions{display:flex;gap:10px;justify-content:flex-end;flex-wrap:wrap}
.paper-print{display:none}
@media print{
  body:has(.paper-print)>*:not(.paper-print){display:none!important}
  html:has(.paper-print),body:has(.paper-print){overflow:visible!important;background:white!important;height:auto!important;width:auto!important}
  .paper-print{display:block;overflow:visible;max-height:none;padding:0;font-size:11pt}
}
</style>
