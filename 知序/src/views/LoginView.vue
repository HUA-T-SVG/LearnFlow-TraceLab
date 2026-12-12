<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  AtSign, Lock, Eye, EyeOff, Sparkles, Loader2, ShieldCheck, Layers,
  Network, Zap, ArrowRight, Cpu
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const appStore = useAppStore()

const username = ref(auth.lastUsername())
const password = ref('learnflow')
const showPwd = ref(false)
const remember = ref(true)
const loading = ref(false)
const error = ref('')
const nameInput = ref<HTMLInputElement>()

const stages = ['摄入', '结构化', '理解', '训练', '记忆', '输出']

function fillDemo() {
  username.value = '林知序'
  password.value = 'learnflow'
  error.value = ''
}

function submit() {
  error.value = ''
  if (!username.value.trim()) {
    error.value = '请输入账号'
    return
  }
  if (password.value.length < 4) {
    error.value = '密码至少 4 位'
    return
  }
  loading.value = true
  window.setTimeout(() => {
    try {
      const session = auth.login(username.value, password.value, remember.value)
      appStore.updateProfile({
        name: session.displayName,
        avatar: session.displayName.slice(0, 1).toUpperCase()
      })
      ElMessage.success(`欢迎回来，${session.displayName}`)
      const redirect = typeof route.query.redirect === 'string' &&
        route.query.redirect.startsWith('/') &&
        !route.query.redirect.startsWith('//')
        ? route.query.redirect
        : '/dashboard'
      router.replace(redirect)
    } catch (e: any) {
      error.value = e?.message || '登录失败，请重试'
    } finally {
      loading.value = false
    }
  }, 680)
}

onMounted(() => nameInput.value?.focus())
</script>

<template>
  <div class="login">
    <div class="login-nav">
      <div class="brand" @click="router.push('/welcome')">
        <div class="brand-mark" />
        <div class="brand-text">
          <div class="brand-name">知序 <span class="dim" style="font-weight: 400">LearnFlow</span></div>
          <div class="brand-sub">AI LEARNING OS</div>
        </div>
      </div>
      <div class="nav-side">
        <span class="chip mint"><span class="status-dot" /> 本地演示 · 无需联网</span>
      </div>
    </div>

    <div class="login-stage">
      <section class="login-hero">
        <div class="eyebrow">WELCOME BACK</div>
        <h1 class="hero-title">
          回到你的<br />
          <span class="grad-text">学习坐标系</span>
        </h1>
        <p class="hero-sub">
          登录后，知序会接续上次的掌握度、到期闪卡与未完成任务，
          从你停下的位置继续，而不是从零开始。
        </p>

        <ul class="hero-points">
          <li><ShieldCheck :size="15" /> 引用溯源，每段结论都能核对原文</li>
          <li><Layers :size="15" /> FSRS 记忆排程，把复习放在遗忘之前</li>
          <li><Network :size="15" /> 掌握度随作答实时回写，驱动下一步规划</li>
        </ul>

        <div class="stage-row">
          <span v-for="s in stages" :key="s" class="stage-pill">{{ s }}</span>
        </div>

        <div class="hero-metrics">
          <div><span class="mono">760</span><span>可引用切片</span></div>
          <div><span class="mono">5</span><span>智能体协同</span></div>
          <div><span class="mono">96</span><span>天学习陪伴</span></div>
        </div>

        <div class="hero-note">
          <Cpu :size="13" />
          <span>离线优先 · 云端可选 · 你的学习数据只保存在这台设备</span>
        </div>
      </section>

      <section class="login-card glass">
        <div class="card-glow" />
        <div class="card-head">
          <div class="ai-orb login-orb" />
          <div>
            <div class="lc-title">登录知序</div>
            <div class="tiny dim">继续你的个性化学习闭环</div>
          </div>
          <span class="chip cyan lc-chip"><Zap :size="10" /> 秒级进入</span>
        </div>

        <form class="login-form" @submit.prevent="submit">
          <label class="field-label" for="login-user">账号</label>
          <div class="input-wrap">
            <AtSign :size="15" />
            <input
              id="login-user" ref="nameInput" v-model="username"
              type="text" placeholder="手机号 / 邮箱 / 昵称" autocomplete="username"
            />
          </div>

          <label class="field-label" for="login-pwd">密码</label>
          <div class="input-wrap">
            <Lock :size="15" />
            <input
              id="login-pwd" v-model="password"
              :type="showPwd ? 'text' : 'password'"
              placeholder="至少 4 位" autocomplete="current-password"
            />
            <button type="button" class="eye-btn" :title="showPwd ? '隐藏密码' : '显示密码'" @click="showPwd = !showPwd">
              <component :is="showPwd ? EyeOff : Eye" :size="15" />
            </button>
          </div>

          <div class="form-row">
            <label class="remember">
              <input v-model="remember" type="checkbox" />
              <span>记住账号</span>
            </label>
            <button type="button" class="link-btn" @click="fillDemo">使用演示账号</button>
          </div>

          <p v-if="error" class="form-error">{{ error }}</p>

          <button class="btn-primary submit-btn" type="submit" :disabled="loading">
            <Loader2 v-if="loading" :size="15" class="spin" />
            <Sparkles v-else :size="15" />
            {{ loading ? '正在建立学习会话…' : '登录并继续学习' }}
            <ArrowRight v-if="!loading" :size="14" style="margin-left: auto" />
          </button>
        </form>

        <div class="demo-hint">
          <Zap :size="11" />
          演示账号：林知序 / learnflow（任意 ≥4 位密码也可登录）
        </div>

        <div class="card-foot">
          <ShieldCheck :size="12" />
          本地鉴权演示：账号信息仅写入浏览器 localStorage，不会上传服务器
        </div>
      </section>
    </div>

    <footer class="login-foot">
      <span>© 2026 知序 LearnFlow</span>
      <span class="dim">全国大学生软件创新大赛 · AI 赋能学习生产力</span>
    </footer>
  </div>
</template>

<style scoped>
.login {
  position: relative; z-index: 2; min-height: 100vh;
  display: flex; flex-direction: column;
  padding: 24px 42px 30px;
}
.login-nav { display: flex; align-items: center; justify-content: space-between; }
.nav-side { display: flex; align-items: center; gap: 10px; }

.login-stage {
  flex: 1; width: 100%; max-width: 1220px; margin: 0 auto;
  display: grid; grid-template-columns: 1.02fr 0.98fr; gap: 64px; align-items: center;
  padding: 36px 0 26px;
}

.hero-title { font-size: 46px; line-height: 1.18; font-weight: 750; letter-spacing: -0.02em; margin: 14px 0 0; }
.hero-sub { font-size: 14px; line-height: 1.85; color: var(--text-2); margin: 18px 0 0; max-width: 480px; }
.hero-points { list-style: none; padding: 0; margin: 24px 0 0; display: flex; flex-direction: column; gap: 12px; }
.hero-points li { display: flex; align-items: center; gap: 10px; font-size: 12.5px; color: var(--text-2); }
.hero-points svg { color: var(--cyan); flex: 0 0 auto; }

.stage-row { display: flex; gap: 7px; flex-wrap: wrap; margin-top: 26px; }
.stage-pill {
  font-size: 10.5px; padding: 5px 11px; border-radius: 20px; color: var(--text-2);
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.025);
}
.stage-pill:nth-child(1) { border-color: rgba(34, 211, 238, 0.3); color: #9beaf7; }
.stage-pill:nth-child(6) { border-color: rgba(45, 212, 191, 0.3); color: #9df3e7; }

.hero-metrics { display: flex; gap: 34px; margin-top: 30px; }
.hero-metrics > div { display: flex; flex-direction: column; gap: 3px; }
.hero-metrics .mono { font-size: 26px; color: #eafcff; letter-spacing: -0.02em; }
.hero-metrics span:last-child { font-size: 9.5px; color: var(--text-3); letter-spacing: 0.04em; }

.hero-note {
  display: inline-flex; align-items: center; gap: 7px; margin-top: 28px;
  font-size: 10px; color: var(--text-3);
}
.hero-note svg { color: var(--mint); }

.login-card {
  position: relative; width: 100%; max-width: 432px; justify-self: end;
  padding: 30px 32px 24px; overflow: hidden;
  background: linear-gradient(162deg, rgba(20, 33, 57, 0.88), rgba(8, 14, 27, 0.92));
  border-color: rgba(34, 211, 238, 0.2);
  box-shadow: 0 40px 110px rgba(1, 5, 14, 0.75), 0 0 50px rgba(34, 211, 238, 0.06);
}
.card-glow {
  position: absolute; top: -120px; right: -80px; width: 300px; height: 300px; border-radius: 50%;
  background: radial-gradient(circle, rgba(34, 211, 238, 0.16), transparent 65%);
  pointer-events: none;
}
.card-head { display: flex; align-items: center; gap: 12px; margin-bottom: 24px; }
.login-orb { width: 38px; height: 38px; flex: 0 0 auto; }
.login-orb::before { inset: -6px; } .login-orb::after { inset: -11px; }
.lc-title { font-size: 17px; font-weight: 700; }
.lc-chip { margin-left: auto; font-size: 9px; }

.login-form { display: flex; flex-direction: column; }
.field-label { font-size: 11px; color: var(--text-3); margin: 0 0 7px; letter-spacing: 0.04em; }
.field-label:not(:first-child) { margin-top: 15px; }
.input-wrap {
  display: flex; align-items: center; gap: 10px; height: 46px; padding: 0 14px;
  border-radius: 12px; border: 1px solid var(--line); background: rgba(8, 15, 28, 0.72);
  color: var(--text-3); transition: 0.2s;
}
.input-wrap:focus-within {
  border-color: rgba(34, 211, 238, 0.55);
  box-shadow: 0 0 0 3px rgba(34, 211, 238, 0.07), 0 0 22px rgba(34, 211, 238, 0.06);
  color: var(--cyan);
}
.input-wrap input {
  flex: 1; min-width: 0; background: transparent; border: none; outline: none;
  color: var(--text); font-size: 13px; font-family: var(--font-sans);
}
.input-wrap input::placeholder { color: var(--text-3); }
.eye-btn {
  width: 26px; height: 26px; border-radius: 7px; display: grid; place-items: center;
  border: none; background: transparent; color: var(--text-3); cursor: pointer; transition: 0.2s;
}
.eye-btn:hover { color: var(--cyan); background: rgba(34, 211, 238, 0.08); }

.form-row { display: flex; align-items: center; justify-content: space-between; margin-top: 14px; }
.remember { display: inline-flex; align-items: center; gap: 7px; font-size: 11px; color: var(--text-3); cursor: pointer; }
.remember input { accent-color: #22d3ee; width: 13px; height: 13px; cursor: pointer; }
.link-btn { border: none; background: transparent; color: var(--cyan); font-size: 11px; cursor: pointer; padding: 0; }
.link-btn:hover { text-decoration: underline; }

.form-error {
  margin: 12px 0 0; padding: 8px 11px; border-radius: 9px; font-size: 11px; color: #ffb8c4;
  border: 1px solid rgba(251, 113, 133, 0.3); background: rgba(251, 113, 133, 0.08);
}

.submit-btn { width: 100%; justify-content: center; margin-top: 18px; height: 44px; font-size: 13px; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.demo-hint {
  display: flex; align-items: flex-start; gap: 6px; margin-top: 16px; padding: 9px 11px;
  border-radius: 10px; border: 1px dashed var(--line); font-size: 9.5px; color: var(--text-3); line-height: 1.6;
}
.demo-hint svg { color: var(--amber); flex: 0 0 auto; margin-top: 1px; }

.card-foot {
  display: flex; align-items: flex-start; gap: 6px; margin-top: 16px; padding-top: 14px;
  border-top: 1px solid var(--line); font-size: 9px; color: var(--text-3); line-height: 1.6;
}
.card-foot svg { color: var(--mint); flex: 0 0 auto; margin-top: 1px; }

.login-foot {
  display: flex; align-items: center; justify-content: space-between;
  font-size: 10px; color: var(--text-3); padding: 0 4px;
}

@media (max-width: 1020px) {
  .login { padding: 20px 24px 24px; }
  .login-stage { grid-template-columns: 1fr; gap: 30px; padding: 26px 0; }
  .login-card { justify-self: start; max-width: 520px; }
  .hero-title { font-size: 38px; }
  .hero-note { display: none; }
}
@media (max-width: 640px) {
  .login { padding: 16px 16px 22px; }
  .nav-side { display: none; }
  .hero-title { font-size: 31px; }
  .hero-metrics { gap: 22px; }
  .login-card { padding: 24px 20px 20px; }
  .login-foot { flex-direction: column; gap: 4px; align-items: flex-start; }
}
</style>
