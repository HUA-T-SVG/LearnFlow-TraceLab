import { createRouter, createWebHashHistory } from 'vue-router'
import { hasSession, useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      redirect: () => {
        if (!hasSession()) return '/login'
        return localStorage.getItem('learnflow.seen') ? '/dashboard' : '/welcome'
      }
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: '登录', sub: 'Sign in' }
    },
    {
      path: '/welcome',
      name: 'welcome',
      component: () => import('@/views/WelcomeView.vue'),
      meta: { title: '知序 LearnFlow', sub: 'AI 学习生产力平台' }
    },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: () => import('@/views/DashboardView.vue'),
      meta: { title: '学习驾驶舱', sub: 'Dashboard', eyebrow: 'LEARNING COCKPIT' }
    },
    {
      path: '/materials',
      name: 'materials',
      component: () => import('@/views/MaterialsView.vue'),
      meta: { title: '资料中枢', sub: 'Materials', eyebrow: 'MATERIAL HUB' }
    },
    {
      path: '/graph',
      name: 'graph',
      component: () => import('@/views/GraphView.vue'),
      meta: { title: '知识图谱', sub: 'Knowledge Graph', eyebrow: 'KNOWLEDGE GRAPH' }
    },
    {
      path: '/tutor',
      name: 'tutor',
      component: () => import('@/views/TutorView.vue'),
      meta: { title: 'AI 私教', sub: 'Tutor Agent', eyebrow: 'TUTOR AGENT' }
    },
    {
      path: '/photo',
      name: 'photo',
      component: () => import('@/views/PhotoTutorView.vue'),
      meta: { title: '拍照讲题', sub: 'Photo Tutor', eyebrow: 'MULTIMODAL TUTOR' }
    },
    {
      path: '/journey',
      name: 'journey',
      component: () => import('@/views/JourneyView.vue'),
      meta: { title: '一条地址的旅程', sub: 'Address Journey', eyebrow: 'CROSS-COURSE JOURNEY' }
    },
    {
      path: '/capture',
      name: 'capture',
      component: () => import('@/views/ExperimentCaptureView.vue'),
      meta: { title: '实验采集', sub: 'Experiment Capture', eyebrow: 'EXPERIMENT CAPTURE' }
    },
    {
      path: '/workbench',
      name: 'workbench',
      component: () => import('@/views/WorkbenchView.vue'),
      meta: { title: '实验工作台', sub: 'TraceLab', eyebrow: 'EXPERIMENT WORKBENCH' }
    },
    {
      path: '/lab',
      name: 'lab',
      component: () => import('@/views/LabView.vue'),
      meta: { title: '408 仿真实验室', sub: 'Simulation Lab', eyebrow: '408 SIMULATION LAB' }
    },
    {
      path: '/quiz',
      name: 'quiz',
      component: () => import('@/views/QuizView.vue'),
      meta: { title: '智能测评', sub: 'Assessment', eyebrow: 'ADAPTIVE ASSESSMENT' }
    },
    {
      path: '/memory',
      name: 'memory',
      component: () => import('@/views/MemoryView.vue'),
      meta: { title: '记忆引擎', sub: 'Memory Engine', eyebrow: 'FSRS MEMORY ENGINE' }
    },
    {
      path: '/plan',
      name: 'plan',
      component: () => import('@/views/PlanView.vue'),
      meta: { title: '学习规划', sub: 'Study Plan', eyebrow: 'ADAPTIVE PLANNER' }
    },
    {
      path: '/review',
      name: 'review',
      component: () => import('@/views/ReviewView.vue'),
      meta: { title: '输出与复盘', sub: 'Review', eyebrow: 'OUTPUT & REVIEW' }
    },
    {
      path: '/group',
      name: 'group',
      component: () => import('@/views/GroupView.vue'),
      meta: { title: '协作激励', sub: 'Study Group', eyebrow: 'LEARNING TOGETHER' }
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' }
  ],
  scrollBehavior: () => ({ top: 0 })
})

router.afterEach((to) => {
  const title = (to.meta.title as string) || '知序 LearnFlow'
  document.title = `${title} · 知序 LearnFlow`
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.name === 'login') {
    return auth.isAuthed ? { path: '/dashboard' } : true
  }
  if (to.name === 'welcome') return true
  if (!auth.isAuthed) {
    return {
      path: '/login',
      query: to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : {}
    }
  }
  return true
})

export default router
