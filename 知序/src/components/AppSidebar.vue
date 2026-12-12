<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { Flame, LogOut } from 'lucide-vue-next'
import { navGroups } from '@/data/nav'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const auth = useAuthStore()
const due = computed(() => store.dueCount)

function isActive(path: string) {
  return route.path === path
}
function go(path: string) {
  router.push(path)
}
async function logout() {
  try {
    await ElMessageBox.confirm('退出后学习进度仍保存在本机，下次登录可继续。', '退出登录', {
      confirmButtonText: '退出', cancelButtonText: '取消', type: 'warning'
    })
  } catch { return }
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <aside class="app-sidebar">
    <div class="brand" @click="go('/dashboard')">
      <div class="brand-mark" />
      <div class="brand-text">
        <div class="brand-name">知序 <span class="dim" style="font-weight: 400">LearnFlow</span></div>
        <div class="brand-sub">AI LEARNING OS</div>
      </div>
    </div>

    <nav class="nav-scroll">
      <div v-for="group in navGroups" :key="group.label">
        <div class="side-section">{{ group.label }}</div>
        <div
          v-for="item in group.items"
          :key="item.path"
          class="nav-item"
          :class="{ active: isActive(item.path) }"
          @click="go(item.path)"
        >
          <component :is="item.icon" class="nav-icon" :size="17" :stroke-width="1.8" />
          <span class="nav-label">{{ item.label }}</span>
          <span v-if="item.path === '/memory' && due > 0" class="nav-badge">{{ due }}</span>
        </div>
      </div>
    </nav>

    <div class="side-footer">
      <div class="streak-mini">
        <Flame :size="15" />
        <span class="mono">{{ store.db.profile.streak }}</span>
        <span class="dim">天连续学习</span>
      </div>
      <div class="profile-card" title="查看我的学习存档" @click="go('/review')">
        <div class="avatar">{{ store.db.profile.avatar }}</div>
        <div class="profile-meta">
          <div class="pn">{{ store.db.profile.name }}</div>
          <div class="ps">{{ store.db.profile.target }}</div>
        </div>
        <button class="logout-mini" title="退出登录" @click.stop="logout">
          <LogOut :size="14" />
        </button>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.streak-mini {
  display: flex; align-items: center; gap: 6px;
  padding: 5px 12px 10px; font-size: 11px; color: #ffb28a;
}
.streak-mini .mono { font-size: 13px; color: #ffd0b8; }
.logout-mini {
  width: 24px; height: 24px; flex: 0 0 auto; border-radius: 8px; display: grid; place-items: center;
  border: 1px solid transparent; background: transparent; color: var(--text-3);
  cursor: pointer; transition: 0.2s; padding: 0;
}
.logout-mini:hover { color: #ffb8c4; border-color: rgba(251, 113, 133, 0.3); background: rgba(251, 113, 133, 0.08); }
@media (max-width: 1280px) {
  .streak-mini { display: none; }
  .logout-mini { display: none; }
}
</style>
