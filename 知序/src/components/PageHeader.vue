<script setup lang="ts">
defineProps<{
  eyebrow?: string
  title: string
  desc?: string
}>()
</script>

<template>
  <section class="page-header reveal">
    <div class="ph-left">
      <div class="eyebrow">{{ eyebrow || 'LEARNFLOW' }}</div>
      <h1 class="ph-title">{{ title }}</h1>
      <p v-if="desc" class="ph-desc">{{ desc }}</p>
    </div>
    <div class="ph-actions"><slot name="actions" /></div>
  </section>
</template>

<style scoped>
.page-header {
  display: flex; align-items: flex-end; gap: 24px;
  margin-bottom: 22px;
}
.ph-left { min-width: 0; }
.ph-title {
  font-size: 27px; font-weight: 700; letter-spacing: -0.01em; margin: 8px 0 0;
  line-height: 1.2;
}
.ph-desc {
  margin: 9px 0 0; font-size: 13px; color: var(--text-2); max-width: 780px; line-height: 1.7;
}
.ph-actions { margin-left: auto; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: flex-end; }
@media (max-width: 760px) {
  .page-header { flex-direction: column; align-items: flex-start; }
  .ph-actions { margin-left: 0; }
}
</style>
