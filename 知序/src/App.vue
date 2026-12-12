<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppSidebar from '@/components/AppSidebar.vue'
import TopBar from '@/components/TopBar.vue'

const route = useRoute()
const isBare = computed(() => route.name === 'welcome' || route.name === 'login')
</script>

<template>
  <div class="app-root">
    <div class="bg-stage">
      <div class="bg-grid" />
      <div class="bg-orb a" />
      <div class="bg-orb b" />
      <div class="bg-orb c" />
    </div>

    <template v-if="!isBare">
      <AppSidebar />
      <div class="app-main">
        <TopBar />
        <main class="page-wrap">
          <router-view v-slot="{ Component }">
            <transition name="page" mode="out-in">
              <component :is="Component" />
            </transition>
          </router-view>
        </main>
      </div>
    </template>

    <router-view v-else />
  </div>
</template>
