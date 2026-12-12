<script setup lang="ts">
import { useRouter } from 'vue-router'
import {
  ArrowRight, Sparkles, ShieldCheck, Network, ListChecks, Layers, Cpu,
  GitBranch, Play, Check, Zap, Target, Brain, LibraryBig, MessagesSquare, CalendarRange, LineChart, Flame
} from 'lucide-vue-next'

const router = useRouter()

function enter() {
  localStorage.setItem('learnflow.seen', '1')
  router.push('/dashboard')
}

const stages = [
  { key: '摄入', en: 'INGEST', desc: '多模态解析', icon: LibraryBig },
  { key: '结构化', en: 'STRUCTURE', desc: '知识点图谱', icon: Network },
  { key: '理解', en: 'COMPREHEND', desc: '引用式讲解', icon: MessagesSquare },
  { key: '训练', en: 'TRAIN', desc: '自适应命题', icon: ListChecks },
  { key: '记忆', en: 'RETAIN', desc: 'FSRS 调度', icon: Layers },
  { key: '输出', en: 'EXPRESS', desc: '复盘与交付', icon: LineChart }
]

const features = [
  { icon: ShieldCheck, title: '引用溯源', en: 'CITATION-FIRST RAG', desc: '每段结论强制标注资料与页码，点击即可跳转原文核对，幻觉率可度量。', tone: 'cyan' },
  { icon: GitBranch, title: '五智能体协同', en: 'MULTI-AGENT', desc: '解析、图谱、教练、命题、复盘各司其职，由编排器按学习状态路由。', tone: 'violet' },
  { icon: Layers, title: 'FSRS 记忆引擎', en: 'MEMORY SCHEDULER', desc: '为每张卡维护稳定度与难度，到期队列每天自动生成，错题自动转卡。', tone: 'mint' },
  { icon: Target, title: '掌握度驱动', en: 'MASTERY LOOP', desc: '每次作答回写知识点掌握度，掌握度再驱动命题难度与下一步规划。', tone: 'amber' },
  { icon: Cpu, title: '本地优先双引擎', en: 'OFFLINE-FIRST', desc: '离线也能讲解、出题与复习；配置云端模型后自动切换，失败自动降级。', tone: 'cyan' },
  { icon: Brain, title: '学习状态总线', en: 'STATE BUS', desc: '跨会话记住你学到哪、错在哪、三天后该复习什么，而不是从零开始。', tone: 'violet' }
]

const metrics = [
  { v: '6', u: '阶段闭环', d: '摄入 → 输出' },
  { v: '5', u: '智能体', d: '状态驱动路由' },
  { v: '760', u: '资料切片', d: '可检索、可引用' },
  { v: '0.28', u: '元 / 日', d: '单用户模型成本' }
]
</script>

<template>
  <div class="welcome">
    <nav class="welcome-nav">
      <div class="brand" @click="router.push('/welcome')">
        <div class="brand-mark" />
        <div class="brand-text">
          <div class="brand-name">知序 <span class="dim" style="font-weight: 400">LearnFlow</span></div>
          <div class="brand-sub">AI LEARNING OS</div>
        </div>
      </div>
      <div class="nav-links">
        <a href="#features">产品能力</a>
        <a href="#loop">学习闭环</a>
        <a href="#tech">技术底座</a>
      </div>
      <button class="btn-primary" @click="enter">
        进入工作台 <ArrowRight :size="15" />
      </button>
    </nav>

    <section class="hero">
      <div class="hero-left">
        <div class="hero-badge">
          <span class="status-dot" />
          全国大学生软件创新大赛 · AI 赋能学习生产力
        </div>
        <h1 class="hero-title">
          让 AI 接管学习的<br />
          <span class="grad-text">顺序与节奏</span>
        </h1>
        <p class="hero-sub">
          知序 LearnFlow 不是一个更会聊天的 AI。它把你的资料变成知识图谱，
          用五智能体协同完成讲解、命题、批改与复盘，最后交付一份
          <strong>带掌握度刻度的每日学习方案</strong>。
        </p>
        <div class="hero-actions">
          <button class="btn-primary hero-cta" @click="enter">
            <Play :size="15" /> 体验完整学习闭环
          </button>
          <a class="btn-ghost hero-ghost" href="#loop">看看它如何工作 <ArrowRight :size="14" /></a>
        </div>
        <div class="hero-tags">
          <span class="chip cyan"><ShieldCheck :size="12" /> 回答可溯源</span>
          <span class="chip violet"><Cpu :size="12" /> 离线可用</span>
          <span class="chip mint"><Layers :size="12" /> FSRS 排程</span>
          <span class="chip amber"><Zap :size="12" /> 90 秒生成计划</span>
        </div>
      </div>

      <div class="hero-visual">
        <div class="orbit-stage">
          <div class="orbit-glow" />
          <div class="orbit-ring r1" />
          <div class="orbit-ring r2" />
          <div class="orbit-ring r3" />
          <div class="orbit-scan" />
          <div class="core">
            <div class="ai-orb core-orb" />
            <div class="core-label">
              <div class="mono">LEARNFLOW CORE</div>
              <div class="tiny dim">状态驱动 · 本地推理</div>
            </div>
          </div>

          <div class="orbit-node n1"><span class="on-dot" />摄入</div>
          <div class="orbit-node n2"><span class="on-dot" />结构化</div>
          <div class="orbit-node n3"><span class="on-dot" />理解</div>
          <div class="orbit-node n4"><span class="on-dot" />训练</div>
          <div class="orbit-node n5"><span class="on-dot" />记忆</div>
          <div class="orbit-node n6"><span class="on-dot" />输出</div>

          <div class="float-chip fc1">
            <span class="fc-k">最短路径</span>
            <span class="fc-v down">0.20</span>
            <span class="fc-bar"><i style="width: 20%" /></span>
          </div>
          <div class="float-chip fc2">
            <ShieldCheck :size="13" />
            <span>引用 P208 · 已校验</span>
          </div>
          <div class="float-chip fc3">
            <Flame :size="13" />
            <span class="mono">12</span><span class="dim">天连续</span>
          </div>
        </div>
      </div>
    </section>

    <section class="metric-strip">
      <div v-for="m in metrics" :key="m.u" class="metric">
        <div class="metric-v mono">{{ m.v }}<span>{{ m.u }}</span></div>
        <div class="metric-d">{{ m.d }}</div>
      </div>
    </section>

    <section id="features" class="section">
      <div class="section-kicker">WHY DIFFERENT</div>
      <h2 class="section-title">不是聊天入口，而是<span class="grad-text">学习生产线</span></h2>
      <p class="section-desc">
        通用大模型是无状态工具——它不知道你昨天学到哪，也不知道三天后该复习什么。
        知序把教学法固化为代码流程，让 AI 在每一步只负责执行与判断。
      </p>
      <div class="feature-grid">
        <div v-for="(f, i) in features" :key="f.title" class="glass glass-hover feature-card reveal" :class="`d${i + 1}`">
          <div class="feature-icon" :class="f.tone"><component :is="f.icon" :size="20" /></div>
          <div class="feature-en mono">{{ f.en }}</div>
          <h3>{{ f.title }}</h3>
          <p>{{ f.desc }}</p>
          <div class="feature-glow" :class="f.tone" />
        </div>
      </div>
    </section>

    <section id="loop" class="section loop-section">
      <div class="section-kicker">THE LEARNING LOOP</div>
      <h2 class="section-title">六个阶段，一条<span class="grad-text">数据贯通</span>的线</h2>
      <p class="section-desc">每个阶段的产出物就是下一阶段的输入，学习状态在环节之间持续累积。</p>

      <div class="loop-track">
        <div v-for="(s, i) in stages" :key="s.key" class="loop-node">
          <div class="ln-index mono">0{{ i + 1 }}</div>
          <div class="ln-icon"><component :is="s.icon" :size="19" /></div>
          <div class="ln-key">{{ s.key }}</div>
          <div class="ln-en mono">{{ s.en }}</div>
          <div class="ln-desc">{{ s.desc }}</div>
          <div v-if="i < stages.length - 1" class="ln-link"><i /></div>
        </div>
      </div>

      <div class="loop-proof glass">
        <div class="lp-left">
          <div class="eyebrow">CLOSED LOOP IN 90 MINUTES</div>
          <h3>今天打开，就是一份不超过 90 分钟的任务清单</h3>
          <ul>
            <li><Check :size="14" /> 5 张到期闪卡先唤醒记忆</li>
            <li><Check :size="14" /> 25 分钟精读最薄弱考点，带页码引用</li>
            <li><Check :size="14" /> 6 道自适应题验证，错题自动转闪卡</li>
            <li><Check :size="14" /> 10 分钟口述复盘，生成明日计划</li>
          </ul>
        </div>
        <div class="lp-right">
          <div class="lp-stat"><span class="mono">12</span><span>天连续学习</span></div>
          <div class="lp-stat"><span class="mono">+7.4</span><span>本周掌握度</span></div>
          <div class="lp-stat"><span class="mono">86%</span><span>记忆留存率</span></div>
        </div>
      </div>
    </section>

    <section id="tech" class="section tech-section">
      <div class="tech-card glass">
        <div>
          <div class="section-kicker">ENGINEERING TRUTH</div>
          <h2 class="section-title" style="margin-top: 8px">技术不是堆料，<br /><span class="grad-text">是分工与取舍</span></h2>
          <p class="section-desc" style="text-align: left">
            混合检索 RRF 融合、引用合法性校验、结构化输出与自检、模型分级路由、
            夜间预生成与结果缓存——每一条都对应一个真实约束：准确、稳定、成本、可离线。
          </p>
          <div class="tech-chips">
            <span class="chip">Vue 3 + Vite</span>
            <span class="chip">RAG + RRF</span>
            <span class="chip">FSRS-5</span>
            <span class="chip">Bloom Taxonomy</span>
            <span class="chip">Offline First</span>
            <span class="chip">Citation Verify</span>
          </div>
        </div>
        <div class="tech-matrix">
          <div class="tm-row">
            <div class="tm-k">讲解请求首字</div>
            <div class="tm-bar"><i style="width: 88%" /></div>
            <div class="tm-v mono">&lt; 2s</div>
          </div>
          <div class="tm-row">
            <div class="tm-k">Top5 检索命中</div>
            <div class="tm-bar"><i style="width: 85%" /></div>
            <div class="tm-v mono">≥ 85%</div>
          </div>
          <div class="tm-row">
            <div class="tm-k">100 页解析</div>
            <div class="tm-bar"><i style="width: 92%" /></div>
            <div class="tm-v mono">&lt; 3min</div>
          </div>
          <div class="tm-row">
            <div class="tm-k">日均模型成本</div>
            <div class="tm-bar"><i style="width: 28%" /></div>
            <div class="tm-v mono">≤ ¥0.3</div>
          </div>
          <div class="tm-note">设计目标值 · 用于指导选型与压测</div>
        </div>
      </div>
    </section>

    <section class="final-cta">
      <div class="final-glow" />
      <div class="eyebrow" style="justify-content: center">START YOUR LEARNING LOOP</div>
      <h2>把「看不完、记不住、练不到位」<br /><span class="grad-text">交给一条闭环</span></h2>
      <p>资料已经在里面等你。今天的学习顺序，由状态决定。</p>
      <button class="btn-primary hero-cta" @click="enter">
        进入我的学习驾驶舱 <ArrowRight :size="15" />
      </button>
      <div class="foot">知序 LearnFlow · 全国大学生软件创新大赛参赛作品 · Trae AI 原生开发</div>
    </section>
  </div>
</template>

<style scoped>
.welcome { position: relative; z-index: 1; min-height: 100vh; padding-bottom: 40px; }
.welcome-nav {
  max-width: 1320px; margin: 0 auto; padding: 24px 34px;
  display: flex; align-items: center; gap: 26px;
}
.nav-links { display: flex; gap: 28px; margin-left: auto; }
.nav-links a { font-size: 12.5px; color: var(--text-2); transition: 0.2s; }
.nav-links a:hover { color: var(--cyan); }
@media (max-width: 820px) { .nav-links { display: none; } .welcome-nav .btn-primary { margin-left: auto; } }

.hero {
  max-width: 1320px; margin: 0 auto; padding: 54px 34px 20px;
  display: grid; grid-template-columns: 1.05fr 0.95fr; gap: 40px; align-items: center;
  min-height: 640px;
}
@media (max-width: 980px) { .hero { grid-template-columns: 1fr; padding-top: 28px; } .hero-visual { display: none; } }

.hero-badge {
  display: inline-flex; align-items: center; gap: 8px;
  font-size: 11px; letter-spacing: 0.08em; color: #9fe9f5;
  padding: 7px 14px; border-radius: 30px;
  border: 1px solid rgba(34, 211, 238, 0.25); background: rgba(34, 211, 238, 0.08);
}
.hero-title {
  font-size: clamp(42px, 4.6vw, 66px); line-height: 1.08; letter-spacing: -0.03em;
  font-weight: 750; margin: 24px 0 0;
}
.hero-sub {
  font-size: 14.5px; line-height: 1.9; color: var(--text-2); max-width: 580px; margin: 22px 0 0;
}
.hero-sub strong { color: #dff8ff; font-weight: 600; }
.hero-actions { display: flex; align-items: center; gap: 14px; margin-top: 30px; flex-wrap: wrap; }
.hero-cta { height: 46px; padding: 0 24px; font-size: 14px; border-radius: 13px; }
.hero-ghost { height: 46px; padding: 0 20px; font-size: 13px; border-radius: 13px; }
.hero-tags { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 24px; }

.hero-visual { display: flex; justify-content: center; }
.orbit-stage { position: relative; width: 480px; height: 480px; display: grid; place-items: center; }
.orbit-glow {
  position: absolute; inset: 12%; border-radius: 50%;
  background: radial-gradient(circle, rgba(34, 211, 238, 0.16), rgba(139, 92, 246, 0.1) 45%, transparent 70%);
  filter: blur(18px);
}
.orbit-ring {
  position: absolute; border-radius: 50%; border: 1px solid rgba(110, 170, 230, 0.18);
}
.orbit-ring.r1 { inset: 6%; border-style: dashed; animation: spinSlow 60s linear infinite; }
.orbit-ring.r2 { inset: 20%; border-color: rgba(139, 92, 246, 0.22); animation: spinSlow 42s linear infinite reverse; }
.orbit-ring.r3 { inset: 33%; border-color: rgba(34, 211, 238, 0.26); }
.orbit-scan {
  position: absolute; inset: 4%; border-radius: 50%;
  background: conic-gradient(from 0deg, rgba(34, 211, 238, 0.16), transparent 22%, transparent 78%, rgba(139, 92, 246, 0.14));
  mask: radial-gradient(circle, transparent 58%, #000 60%);
  -webkit-mask: radial-gradient(circle, transparent 58%, #000 60%);
  animation: spinSlow 14s linear infinite;
}
.core { position: relative; display: flex; flex-direction: column; align-items: center; gap: 16px; z-index: 2; }
.core-orb { width: 104px; height: 104px; }
.core-label { text-align: center; }
.core-label .mono { font-size: 10px; letter-spacing: 0.24em; color: #9fe9f5; }
.core-label .tiny { margin-top: 3px; }

.orbit-node {
  position: absolute; display: inline-flex; align-items: center; gap: 6px;
  padding: 6px 12px; border-radius: 20px; font-size: 11px; color: #cfe8ff;
  background: rgba(10, 19, 35, 0.85); border: 1px solid rgba(122, 190, 255, 0.22);
  box-shadow: 0 8px 26px rgba(0, 0, 0, 0.35); z-index: 3;
  animation: floatY 5s ease-in-out infinite;
}
.on-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--cyan); box-shadow: 0 0 8px var(--cyan); }
.n1 { top: 6%; left: 44%; } .n2 { top: 23%; right: 1%; animation-delay: -0.8s; }
.n3 { bottom: 24%; right: 3%; animation-delay: -1.6s; } .n4 { bottom: 5%; left: 44%; animation-delay: -2.4s; }
.n5 { bottom: 24%; left: 2%; animation-delay: -3.2s; } .n6 { top: 23%; left: 0; animation-delay: -4s; }
@keyframes floatY { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }

.float-chip {
  position: absolute; display: flex; align-items: center; gap: 7px;
  padding: 9px 12px; border-radius: 12px; font-size: 10.5px; z-index: 4;
  background: rgba(11, 21, 38, 0.9); border: 1px solid var(--line);
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45); backdrop-filter: blur(10px);
  animation: floatY 6s ease-in-out infinite;
}
.fc1 { top: 12%; right: 6%; flex-direction: column; align-items: flex-start; gap: 4px; animation-delay: -1.2s; }
.fc-k { color: var(--text-2); }
.fc-v { font-family: var(--font-mono); font-size: 14px; }
.fc-bar { width: 84px; height: 3px; border-radius: 3px; background: rgba(255, 255, 255, 0.1); overflow: hidden; }
.fc-bar i { display: block; height: 100%; background: var(--rose); }
.fc2 { bottom: 12%; right: 8%; color: #9fe9f5; animation-delay: -3.4s; }
.fc3 { bottom: 14%; left: 4%; animation-delay: -2.2s; }

.metric-strip {
  max-width: 1252px; margin: 10px auto 0; padding: 0 34px;
  display: grid; grid-template-columns: repeat(4, 1fr);
  border-top: 1px solid var(--line); border-bottom: 1px solid var(--line);
}
.metric { padding: 22px 16px; border-right: 1px solid var(--line); }
.metric:last-child { border-right: none; }
.metric-v { font-size: 30px; font-weight: 600; letter-spacing: -0.02em; }
.metric-v span { font-size: 12px; color: var(--text-3); margin-left: 5px; font-family: var(--font-sans); }
.metric-d { font-size: 11px; color: var(--text-3); margin-top: 5px; }
@media (max-width: 760px) { .metric-strip { grid-template-columns: repeat(2, 1fr); } }

.section { max-width: 1320px; margin: 0 auto; padding: 90px 34px 10px; }
.section-kicker { font-size: 10px; letter-spacing: 0.24em; color: var(--cyan); font-family: var(--font-mono); }
.section-title { font-size: clamp(28px, 3vw, 40px); line-height: 1.18; letter-spacing: -0.02em; margin: 12px 0 0; font-weight: 700; }
.section-desc { font-size: 13.5px; color: var(--text-2); line-height: 1.9; max-width: 720px; margin: 16px 0 0; }

.feature-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 36px; }
@media (max-width: 980px) { .feature-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 620px) { .feature-grid { grid-template-columns: 1fr; } }
.feature-card { padding: 24px; overflow: hidden; }
.feature-icon {
  width: 44px; height: 44px; border-radius: 13px; display: grid; place-items: center;
  background: rgba(34, 211, 238, 0.12); color: var(--cyan); border: 1px solid rgba(34, 211, 238, 0.22);
}
.feature-icon.violet { background: rgba(139, 92, 246, 0.13); color: #c4b5fd; border-color: rgba(139, 92, 246, 0.25); }
.feature-icon.mint { background: rgba(45, 212, 191, 0.12); color: #9df3e7; border-color: rgba(45, 212, 191, 0.25); }
.feature-icon.amber { background: rgba(251, 191, 36, 0.12); color: #ffe1a0; border-color: rgba(251, 191, 36, 0.25); }
.feature-en { font-size: 9.5px; letter-spacing: 0.16em; color: var(--text-3); margin-top: 18px; }
.feature-card h3 { font-size: 16px; margin: 7px 0 0; font-weight: 650; }
.feature-card p { font-size: 12px; line-height: 1.8; color: var(--text-2); margin: 9px 0 0; }
.feature-glow { position: absolute; width: 140px; height: 140px; border-radius: 50%; right: -50px; bottom: -60px; background: rgba(34, 211, 238, 0.14); filter: blur(40px); pointer-events: none; }
.feature-glow.violet { background: rgba(139, 92, 246, 0.16); }
.feature-glow.mint { background: rgba(45, 212, 191, 0.13); }
.feature-glow.amber { background: rgba(251, 191, 36, 0.12); }

.loop-track { display: flex; gap: 8px; margin-top: 40px; }
.loop-node { position: relative; flex: 1; padding: 18px 14px; border-radius: 16px; border: 1px solid var(--line); background: rgba(13, 22, 40, 0.55); }
.ln-index { font-size: 10px; color: var(--cyan); }
.ln-icon { width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center; margin-top: 16px; background: rgba(34, 211, 238, 0.08); color: #8ef2ff; border: 1px solid rgba(34, 211, 238, 0.2); }
.ln-key { font-size: 15px; font-weight: 650; margin-top: 12px; }
.ln-en { font-size: 9px; letter-spacing: 0.14em; color: var(--text-3); margin-top: 4px; }
.ln-desc { font-size: 10.5px; color: var(--text-3); margin-top: 8px; }
.ln-link { position: absolute; right: -12px; top: 50%; width: 16px; height: 1px; z-index: 2; }
.ln-link i { display: block; height: 1px; background: linear-gradient(90deg, rgba(34, 211, 238, 0.5), rgba(139, 92, 246, 0.35)); }
@media (max-width: 980px) { .loop-track { flex-wrap: wrap; } .loop-node { flex: 1 1 28%; } .ln-link { display: none; } }

.loop-proof { display: grid; grid-template-columns: 1.5fr 1fr; gap: 20px; padding: 30px; margin-top: 28px; }
.loop-proof h3 { font-size: 21px; margin: 10px 0 16px; letter-spacing: -0.01em; }
.loop-proof ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
.loop-proof li { display: flex; align-items: center; gap: 9px; font-size: 12.5px; color: var(--text-2); }
.loop-proof li svg { color: var(--mint); flex: 0 0 auto; }
.lp-right { display: grid; gap: 10px; align-content: center; }
.lp-stat { display: flex; align-items: baseline; gap: 10px; padding: 13px 16px; border-radius: 12px; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--line); }
.lp-stat .mono { font-size: 24px; color: #dff8ff; }
.lp-stat span:last-child { font-size: 11px; color: var(--text-3); }
@media (max-width: 820px) { .loop-proof { grid-template-columns: 1fr; } }

.tech-card { display: grid; grid-template-columns: 1.15fr 1fr; gap: 40px; padding: 40px; }
@media (max-width: 900px) { .tech-card { grid-template-columns: 1fr; } }
.tech-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px; }
.tech-matrix { display: flex; flex-direction: column; gap: 15px; justify-content: center; }
.tm-row { display: grid; grid-template-columns: 110px 1fr 62px; align-items: center; gap: 12px; }
.tm-k { font-size: 11.5px; color: var(--text-2); }
.tm-bar { height: 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.tm-bar i { display: block; height: 100%; background: var(--grad); border-radius: inherit; }
.tm-v { font-size: 11.5px; color: #9fe9f5; text-align: right; }
.tm-note { font-size: 10px; color: var(--text-3); margin-top: 4px; }

.final-cta { position: relative; max-width: 1320px; margin: 100px auto 0; padding: 0 34px; text-align: center; }
.final-glow { position: absolute; left: 50%; top: -40px; width: 520px; height: 220px; transform: translateX(-50%); background: radial-gradient(ellipse, rgba(34, 211, 238, 0.16), transparent 70%); filter: blur(30px); pointer-events: none; }
.final-cta h2 { font-size: clamp(30px, 3.6vw, 46px); line-height: 1.2; letter-spacing: -0.02em; margin: 16px 0 0; font-weight: 700; }
.final-cta p { font-size: 13.5px; color: var(--text-2); margin: 16px 0 28px; }
.foot { font-size: 10.5px; color: var(--text-3); margin-top: 46px; letter-spacing: 0.04em; }
</style>
