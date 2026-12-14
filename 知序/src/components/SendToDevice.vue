<script setup lang="ts">
import { Send } from 'lucide-vue-next'
import { devices, type Device } from '@/api/projectRoom'

defineProps<{ device: Device; peers: Partial<Record<Device, number>> }>()
defineEmits<{ send: [target: Device] }>()
</script>

<template>
  <div class="send">
    <Send :size="13" aria-hidden="true" />
    <template v-for="(label, key) in devices" :key="key">
      <button v-if="key !== device" type="button" :disabled="!peers[key]"
        :title="peers[key] ? '在' + label + '定位这条记录' : '请先在' + label + '打开同一项目'"
        :data-send="key" @click="$emit('send', key)">发到{{ label }}</button>
    </template>
  </div>
</template>

<style scoped>
.send { color: var(--text-2); display: flex; align-items: center; flex-wrap: wrap; gap: 9px; padding: 3px 6px; }
.send button { color: var(--cyan); border: 0; background: transparent; cursor: pointer; font-size: 12px; padding: 7px 0; }
.send button:disabled { cursor: default; color: var(--text-3); }
.send button:not(:disabled):hover { text-decoration: underline; }
</style>
