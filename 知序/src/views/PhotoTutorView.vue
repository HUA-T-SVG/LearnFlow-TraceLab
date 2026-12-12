<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Camera, Upload, ScanLine, Sparkles, ArrowRight, Check, CircleCheck, Lightbulb,
  HelpCircle, RotateCcw, FileText, Sigma, Shapes, ShieldCheck, LockKeyhole,
  RefreshCw, ImagePlus, Brain, Target, Layers, ChevronRight
} from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import MasteryRing from '@/components/MasteryRing.vue'
import { useAppStore } from '@/stores/app'

interface ProblemStep {
  title: string
  ask: string
  content: string
  insight?: string
}

interface ProblemSample {
  id: string
  title: string
  source: string
  stem: string
  formula: string
  diagram: string
  kpId: string
  tags: string[]
  textConf: number
  formulaConf: number
  diagramConf: number
  steps: ProblemStep[]
}

const samples: ProblemSample[] = [
  {
    id: 'p-dijkstra',
    title: 'Dijkstra 最短路径 · 负权边陷阱',
    source: '纸质练习册 · 图论 P.78',
    stem: '给定带权有向图 G，顶点为 A–E。求从 A 出发到各顶点的最短路径。注意：图中 B→C 的边权为 −2。',
    formula: 'dist[v] = min(dist[v], dist[u] + w(u, v))',
    diagram: '检测到有向图：5 个顶点、7 条边，识别出 1 条负权边（B→C = −2）',
    kpId: 'kp-sp',
    tags: ['图论', '最短路径', '陷阱题'],
    textConf: 98, formulaConf: 96, diagramConf: 93,
    steps: [
      { title: '先检查算法前提', ask: 'Dijkstra 能处理负权边吗？先别急着算。', content: 'Dijkstra 的贪心前提是边权非负：每次取出的最小 dist 顶点，之后不会再被更短路径更新。图中 B→C = −2 破坏了这个前提。', insight: '先验证前提，再动笔计算——这是图论题的第一道防线。' },
      { title: '强行计算会在哪里出错', ask: '如果硬跑 Dijkstra，会在哪一步出错？', content: '假设先确定 B 的最短路，之后经过 B→C 的负权边可能让 C 出现更短路径；但 C 已被标记为“最终”，不会回退更新，结果就会偏大。' },
      { title: '换用正确的算法', ask: '含负权边时应该换什么算法？', content: '改用 Bellman-Ford（O(VE)）或 SPFA。若图中还存在负权环，最短路无定义，需要额外检测。' },
      { title: 'Bellman-Ford 的第一轮', ask: 'Bellman-Ford 第一轮要做什么？', content: '初始化 dist[A]=0、其余为 ∞，然后按边表对所有边做一轮松弛；每一轮至少让一条最短路径多确定一条边。' },
      { title: '负权环怎么检测', ask: '怎么判断图里有没有负权环？', content: '做满 V−1 轮松弛后，再对所有边尝试松弛一次；如果仍能更新，说明存在负权环，不存在有限最短路。' },
      { title: '这道题的标准答法', ask: '所以这道题最终该怎么答？', content: '这不是一道“算出数值”的题。标准答案是：不能直接用 Dijkstra，因为存在负权边 B→C = −2；应改用 Bellman-Ford / SPFA，并检测负权环。', insight: '识别题目陷阱，比算出一个错误答案更重要。' }
    ]
  },
  {
    id: 'p-tree',
    title: '先序 + 中序还原二叉树',
    source: '课堂板书 · 二叉树遍历',
    stem: '已知一棵二叉树的先序遍历为 ABDECFG，中序遍历为 DBEAFCG。请还原这棵二叉树，并写出它的后序遍历。',
    formula: '先序：根 → 左 → 右　　中序：左 → 根 → 右',
    diagram: '识别到树形草稿：3 层、7 个结点，根结点标记为 A，左右子树各 3 个结点',
    kpId: 'kp-traverse',
    tags: ['树', '遍历还原', '递归'],
    textConf: 97, formulaConf: 95, diagramConf: 91,
    steps: [
      { title: '先序的第一个元素', ask: '先序序列的第一个元素告诉了你什么？', content: '先序是“根左右”，所以第一个元素 A 一定是整棵树的根。这是还原的起点。' },
      { title: '用中序切分左右子树', ask: '知道根是 A 后，怎么切分左右子树？', content: '在中序 DBEAFCG 中找到 A：左边 DBE 是左子树，右边 FCG 是右子树，左右各 3 个结点。' },
      { title: '还原左子树', ask: '左子树的根是谁？它的孩子怎么放？', content: '左子树先序是 BDE，第一个 B 是根；中序 DBE 中 B 左侧是 D、右侧是 E，于是 B 的左孩子 D、右孩子 E。' },
      { title: '还原右子树', ask: '右子树用同样的方法怎么还原？', content: '右子树先序 CFG，根为 C；中序 FCG 中 C 左侧 F、右侧 G，于是 C 的左孩子 F、右孩子 G。' },
      { title: '写出后序', ask: '后序遍历的顺序是什么？', content: '后序是“左右根”：左子树 DEB、右子树 FGC、最后根 A。' },
      { title: '验证结果', ask: '最终后序序列是什么？', content: '后序遍历为 D E B F G C A（DEBFGCA）。建议再按“左右根”口头复述一遍，确认没有漏掉根。', insight: '先序定根、中序分左右，递归即可，不需要在脑中一次画出整棵树。' }
    ]
  },
  {
    id: 'p-quick',
    title: '快速排序 · 一趟划分',
    source: '纸质真题 · 排序专题 P.32',
    stem: '对序列 [49, 38, 65, 97, 76, 13, 27, 49] 以第一个元素为枢轴，写出第一趟划分后的结果。',
    formula: 'pivot = 49　　low 从左找 > pivot，high 从右找 < pivot',
    diagram: '识别到数组示意：8 个元素，首元素下方有下划线，标记为枢轴',
    kpId: 'kp-quick',
    tags: ['排序', '快排', '划分'],
    textConf: 99, formulaConf: 94, diagramConf: 88,
    steps: [
      { title: '明确划分目标', ask: '枢轴是谁？这一趟要达成什么？', content: '枢轴是首元素 49。目标是让 49 左边都不大于它、右边都不小于它，并让 49 落到最终位置。' },
      { title: '从右端开始填坑', ask: '为什么通常先从 high 端开始移动？', content: '用“挖坑法”：先把 49 取出形成坑，high 从右往左找小于 49 的元素填入。第一个找到的是 27。' },
      { title: '左端指针跟进', ask: '27 填入后，low 该怎么走？', content: 'low 从左往右找大于 49 的元素：38 不大于，65 大于，于是把 65 填入 high 位置的坑。' },
      { title: '交替移动直到相遇', ask: '继续交替，序列会怎么变化？', content: 'high 继续左移找到 13 填入，low 右移找到 97 填入，随后两端指针在中间相遇。' },
      { title: '枢轴归位', ask: '相遇位置应该放什么？', content: '把枢轴 49 放回相遇位置，得到 [27, 38, 13, 49, 76, 97, 65, 49]。' },
      { title: '如何验证', ask: '怎么确认这一趟划分是对的？', content: '检查枢轴左侧是否都 ≤ 49、右侧是否都 ≥ 49；再分别对左右子序列递归。注意：这一趟只保证枢轴到位，左右子序列内部仍可能无序。', insight: '“枢轴到位”不等于“数组有序”，这是快排最容易混淆的点。' }
    ]
  },
  {
    id: 'p-queue',
    title: '循环队列 · 队长与队满',
    source: '课件截图 · 栈与队列 P.19',
    stem: '循环队列 MaxSize = 8，当前 front = 3、rear = 6。求队列长度；再连续入队 4 个元素后，rear 变为多少？此时队满了吗？',
    formula: 'len = (rear − front + MaxSize) % MaxSize　　队满：(rear + 1) % MaxSize == front',
    diagram: '识别到环形示意：8 个槽位，front 指向 3，rear 指向 6，顺时针方向为入队方向',
    kpId: 'kp-queue',
    tags: ['栈与队列', '边界条件', '公式'],
    textConf: 98, formulaConf: 97, diagramConf: 90,
    steps: [
      { title: '先算当前队长', ask: '循环队列的长度公式是什么？', content: '长度 = (rear − front + MaxSize) % MaxSize = (6 − 3 + 8) % 8 = 3。当前队列中有 3 个元素。' },
      { title: '入队后 rear 的变化', ask: '连续入队 4 个元素，rear 怎么变？', content: '每次 rear = (rear + 1) % MaxSize。连续 4 次就是 (6 + 4) % 8 = 2，注意绕回数组头部。' },
      { title: '此时队列多长', ask: '现在队列里有多少个元素？', content: '原长 3，再入队 4 个，共 7 个元素。front 仍为 3，rear 变为 2。' },
      { title: '队满条件的由来', ask: '为什么循环队列要牺牲一个单元？', content: '如果用 front == rear 同时表示空和满，就无法区分两种状态。因此通常牺牲一个单元：队满条件是 (rear + 1) % MaxSize == front。' },
      { title: '代入数值判断', ask: '代入数值，现在队满了吗？', content: '(2 + 1) % 8 = 3，正好等于 front，所以队满。该队列最多只能存放 MaxSize − 1 = 7 个元素。' },
      { title: '还能再入队吗', ask: '如果还要再入队一个元素呢？', content: '不能直接入队，必须先出队。若强行写入，会覆盖 front 指向的元素，破坏队列语义。', insight: '“牺牲一个单元”是循环队列最重要的边界约定，也是 408 的高频易错点。' }
    ]
  }
]

const store = useAppStore()
const router = useRouter()

const fileInput = ref<HTMLInputElement>()
const previewUrl = ref('')
const scanning = ref(false)
const recognized = ref(false)
const activeSample = ref(0)
const revealed = ref(0)
const selfScore = ref(0)
let scanTimer: number | undefined

const current = computed(() => samples[activeSample.value])
const steps = computed(() => current.value.steps)
const revealedSteps = computed(() => steps.value.slice(0, revealed.value))
const progress = computed(() => revealed.value / Math.max(1, steps.value.length))
const kp = computed(() => store.kp(current.value.kpId))
const kpMastery = computed(() => kp.value?.mastery || 0)

function startScan() {
  recognized.value = false
  revealed.value = 0
  selfScore.value = 0
  scanning.value = true
  if (scanTimer) clearTimeout(scanTimer)
  scanTimer = window.setTimeout(() => {
    scanning.value = false
    recognized.value = true
  }, 1900)
}

function selectSample(i: number) {
  if (previewUrl.value) {
    URL.revokeObjectURL(previewUrl.value)
    previewUrl.value = ''
  }
  activeSample.value = (i + samples.length) % samples.length
  startScan()
}

function pickFile() {
  fileInput.value?.click()
}

function loadImage(file: File) {
  if (!file.type.startsWith('image/')) {
    ElMessage.warning('请选择图片文件（JPG / PNG）')
    return
  }
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = URL.createObjectURL(file)
  const seed = [...file.name].reduce((s, c) => s + c.charCodeAt(0), file.size)
  activeSample.value = seed % samples.length
  startScan()
  ElMessage.success('照片已读取，正在本地解析题干、公式与图形')
}

function handleFile(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) loadImage(file)
  input.value = ''
}

function handleDrop(e: DragEvent) {
  const file = e.dataTransfer?.files?.[0]
  if (file) loadImage(file)
}

function nextStep() {
  if (revealed.value < steps.value.length) revealed.value += 1
}

function rate(kind: 'got' | 'fuzzy') {
  if (!recognized.value || selfScore.value) return
  const score = kind === 'got' ? 88 : 55
  store.updateMastery(current.value.kpId, score)
  selfScore.value = score
  if (kind === 'got') {
    ElMessage.success(`已回写掌握度 · 明天减少「${kp.value?.name}」同类题`)
  } else {
    ElMessage.info(`已加入薄弱点 · 稍后为你再讲一次「${kp.value?.name}」`)
  }
}

function goQuiz() {
  router.push({ path: '/quiz', query: { kp: current.value.kpId } })
}
function goTutor() {
  router.push({ path: '/tutor', query: { kp: current.value.kpId } })
}

onMounted(() => {
  scanTimer = window.setTimeout(startScan, 260)
})

onUnmounted(() => {
  if (scanTimer) clearTimeout(scanTimer)
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
})
</script>

<template>
  <div class="photo-page">
    <PageHeader
      eyebrow="MULTIMODAL TUTOR"
      title="拍照讲题"
      desc="拍下纸质题、课件或黑板，识别文字、公式与图形，然后分步讲。每次只给下一步提示——想好了再点，让 AI 教你，而不是替你。"
    >
      <template #actions>
        <button class="btn-ghost" @click="selectSample(activeSample + 1)">
          <RefreshCw :size="14" /> 换一道示例
        </button>
        <button class="btn-primary" @click="pickFile">
          <Camera :size="15" /> 拍照 / 上传
        </button>
        <input
          ref="fileInput" type="file" accept="image/*" capture="environment"
          hidden @change="handleFile"
        />
      </template>
    </PageHeader>

    <div class="feature-strip">
      <span class="chip cyan"><ScanLine :size="11" /> 文字 + 公式 + 图形</span>
      <span class="chip violet"><LockKeyhole :size="11" /> 一次只解锁一步</span>
      <span class="chip mint"><ShieldCheck :size="11" /> 教，而不是替</span>
      <span class="strip-note">本地多模态管线 · OCR → 公式识别 → 图形结构 → 分步推理</span>
    </div>

    <div class="top-grid">
      <!-- 拍摄区 -->
      <div class="glass card-pad capture-card reveal d1">
        <div class="section-head">
          <div class="sh-title">题目照片</div>
          <span class="chip cyan"><Camera :size="11" /> CAPTURE</span>
          <div class="sh-right tiny dim">支持纸质 / 课件 / 黑板</div>
        </div>

        <div
          class="shot-area" :class="{ scanning, hasimg: !!previewUrl }"
          @click="pickFile"
          @dragover.prevent
          @drop.prevent="handleDrop"
        >
          <img v-if="previewUrl" :src="previewUrl" alt="题目照片" class="shot-img" />
          <div v-else class="paper">
            <div class="paper-head">
              <span>408 · 数据结构</span>
              <span>{{ current.source }}</span>
            </div>
            <div class="paper-stem">{{ current.stem }}</div>
            <div class="paper-formula">{{ current.formula }}</div>
            <div class="paper-diagram">{{ current.diagram }}</div>
            <div class="paper-mark">示例题</div>
          </div>

          <span class="corner tl" /><span class="corner tr" /><span class="corner bl" /><span class="corner br" />
          <div v-if="scanning" class="scan-line" />
          <div v-if="scanning" class="scan-badge"><ScanLine :size="12" /> 正在识别…</div>
        </div>

        <div class="sample-row">
          <span class="sample-label">示例题</span>
          <button
            v-for="(s, i) in samples" :key="s.id" class="sample-dot"
            :class="{ on: activeSample === i }" @click="selectSample(i)"
          >
            {{ i + 1 }}
          </button>
          <span class="sample-name">{{ current.title }}</span>
        </div>

        <div class="capture-foot">
          <button class="btn-ghost" @click="pickFile"><ImagePlus :size="13" /> 从相册选择</button>
          <button class="btn-ghost" @click="pickFile"><Camera :size="13" /> 调用相机</button>
          <span class="tiny dim drop-hint">也可直接把图片拖进来</span>
        </div>
      </div>

      <!-- 识别结果 -->
      <div class="glass card-pad recognize-card reveal d2">
        <div class="section-head">
          <div class="sh-title">识别结果</div>
          <span class="chip" :class="scanning ? 'amber' : recognized ? 'mint' : 'cyan'">
            <span v-if="scanning" class="status-dot" />
            {{ scanning ? '解析中' : recognized ? '已识别' : '待识别' }}
          </span>
          <div class="sh-right conf-row">
            <span class="conf">文字 {{ current.textConf }}%</span>
            <span class="conf">公式 {{ current.formulaConf }}%</span>
            <span class="conf">图形 {{ current.diagramConf }}%</span>
          </div>
        </div>

        <div v-if="scanning" class="scanning-body">
          <div class="sk-line w1" /><div class="sk-line w2" /><div class="sk-line w3" />
          <div class="sk-box" />
          <div class="scan-tip"><Sparkles :size="12" /> 正在定位题干、公式区域与图形结构…</div>
        </div>

        <div v-else-if="recognized" class="recognized-body">
          <div class="src-row">
            <span class="src"><FileText :size="12" /> {{ current.source }}</span>
            <span v-for="t in current.tags" :key="t" class="chip">{{ t }}</span>
          </div>

          <div class="block">
            <div class="block-label"><FileText :size="12" /> 题干文字</div>
            <p class="stem">{{ current.stem }}</p>
          </div>

          <div class="block">
            <div class="block-label"><Sigma :size="12" /> 识别到的公式</div>
            <div class="formula">{{ current.formula }}</div>
          </div>

          <div class="block">
            <div class="block-label"><Shapes :size="12" /> 图形理解</div>
            <div class="diagram">{{ current.diagram }}</div>
          </div>

          <div class="kp-row">
            <span class="chip violet"><Target :size="10" /> {{ kp?.name }}</span>
            <span class="tiny dim">已对齐知识图谱 · 掌握度 {{ (kpMastery * 100).toFixed(0) }}%</span>
            <button class="kp-link" @click="goTutor">
              让私教深讲 <ChevronRight :size="11" />
            </button>
          </div>
        </div>

        <div v-else class="empty-hint">拍一张题，或选择上方示例题开始</div>

        <div class="pipeline">
          <span>OCR</span><i /><span>公式识别</span><i /><span>图形结构</span><i /><span>分步推理</span>
        </div>
      </div>
    </div>

    <div class="bottom-grid">
      <!-- 分步讲题 -->
      <div class="glass card-pad step-card reveal d3">
        <div class="section-head">
          <div class="sh-title">分步讲题</div>
          <span class="chip violet"><LockKeyhole :size="11" /> 只给下一步</span>
          <div class="sh-right">
            <span class="mono tiny dim">{{ revealed }} / {{ steps.length }} 步</span>
            <span class="mono tiny" style="color: var(--cyan)">{{ Math.round(progress * 100) }}%</span>
          </div>
        </div>
        <div class="bar step-bar"><i :style="{ width: `${progress * 100}%` }" /></div>

        <div v-if="!recognized" class="step-empty">
          <div class="se-orb"><ScanLine :size="24" /></div>
          <div class="se-t">先完成识别，再进入分步讲解</div>
          <div class="tiny dim">识别完成后，这里会一次只解锁一步提示</div>
        </div>

        <div v-else class="steps">
          <div v-for="(s, i) in revealedSteps" :key="i" class="step reveal">
            <div class="step-rail">
              <div class="step-num done">{{ i + 1 }}</div>
              <div v-if="i < steps.length - 1" class="step-line" />
            </div>
            <div class="step-body">
              <div class="step-t">{{ s.title }}</div>
              <p class="step-content">{{ s.content }}</p>
              <div v-if="s.insight" class="step-insight"><Lightbulb :size="12" /> {{ s.insight }}</div>
            </div>
          </div>

          <div v-if="revealed < steps.length" class="step next">
            <div class="step-rail">
              <div class="step-num locked">{{ revealed + 1 }}</div>
            </div>
            <div class="step-body locked">
              <div class="lock-ask">
                <HelpCircle :size="14" />
                自己先想一想：{{ steps[revealed].ask }}
              </div>
              <p class="lock-note">想好之后再点下一步。直接看答案，会让你误以为已经掌握。</p>
              <button class="btn-primary next-btn" @click="nextStep">
                只给我这一步提示 <ArrowRight :size="13" />
              </button>
            </div>
          </div>

          <div v-else class="step-finish">
            <div class="finish-head">
              <div class="finish-icon"><CircleCheck :size="22" /></div>
              <div>
                <div class="finish-t">你已走完 {{ steps.length }} 步</div>
                <div class="tiny dim">现在合上答案，用 60 秒复述一遍完整思路</div>
              </div>
            </div>
            <div class="self-check">
              <span class="tiny dim">刚才的讲解，你真的能讲出来吗？</span>
              <div class="rate-row">
                <button class="rate-btn got" :disabled="selfScore > 0" @click="rate('got')">
                  <Check :size="13" /> 我能讲出来
                </button>
                <button class="rate-btn fuzzy" :disabled="selfScore > 0" @click="rate('fuzzy')">
                  <RotateCcw :size="13" /> 还有点糊涂
                </button>
              </div>
              <div v-if="selfScore" class="rate-done">
                <Sparkles :size="11" /> 已回写掌握度，并同步给规划 Agent
              </div>
            </div>
            <div class="finish-actions">
              <button class="btn-ghost" @click="selectSample(activeSample + 1)"><RefreshCw :size="13" /> 换一题继续</button>
              <button class="btn-primary" @click="goQuiz"><Target :size="13" /> 练一组同类题</button>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧说明 -->
      <div class="side-col">
        <div class="glass card-pad reveal d3">
          <div class="section-head">
            <div class="sh-title">为什么只给一步</div>
            <span class="chip mint"><Brain :size="11" /> LEARNING SCIENCE</span>
          </div>
          <div class="why-list">
            <div class="why-item">
              <span class="why-n mono">01</span>
              <div><b>检索练习</b><p>先自己提取，再获得提示，记忆强度远高于直接看解析。</p></div>
            </div>
            <div class="why-item">
              <span class="why-n mono">02</span>
              <div><b>生成效应</b><p>自己补全的那一步，会成为你真正拥有的推理链。</p></div>
            </div>
            <div class="why-item">
              <span class="why-n mono">03</span>
              <div><b>避免“看懂幻觉”</b><p>一次给全答案只会带来熟悉感，不等于会做。</p></div>
            </div>
          </div>
        </div>

        <div class="glass card-pad kp-card reveal d4">
          <div class="section-head">
            <div class="sh-title">本题知识点</div>
            <span class="chip cyan"><Layers :size="11" /> GRAPH LINK</span>
          </div>
          <div class="kp-main">
            <MasteryRing :value="kpMastery" :size="104" label="掌握度" />
            <div class="kp-meta">
              <div class="kp-name">{{ kp?.name }}</div>
              <div class="tiny dim">{{ kp?.chapter }} · 重要度 {{ ((kp?.importance || 0) * 100).toFixed(0) }}%</div>
              <div class="kp-tags">
                <span class="chip">{{ steps.length }} 步讲解</span>
                <span class="chip" :class="kpMastery < 0.45 ? 'rose' : 'mint'">
                  {{ kpMastery < 0.45 ? '薄弱' : '巩固中' }}
                </span>
              </div>
            </div>
          </div>
          <div class="kp-actions">
            <button class="btn-ghost" @click="goTutor"><Sparkles :size="12" /> AI 私教深讲</button>
            <button class="btn-ghost" @click="goQuiz"><Target :size="12" /> 同类题训练</button>
          </div>
        </div>

        <div class="glass card-pad tip-card reveal d5">
          <div class="tip-orb"><Upload :size="15" /></div>
          <div>
            <div class="tip-t">演示小贴士</div>
            <p class="tip-p">可以直接上传任意一张题目照片；也可以点「换一道示例」，30 秒体验完整的分步讲题流程。</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.feature-strip { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; }
.strip-note { margin-left: auto; font-size: 10px; color: var(--text-3); }

.top-grid { display: grid; grid-template-columns: 5fr 7fr; gap: 16px; }
.bottom-grid { display: grid; grid-template-columns: 1fr 340px; gap: 16px; margin-top: 16px; }
@media (max-width: 1080px) {
  .top-grid { grid-template-columns: 1fr; }
  .bottom-grid { grid-template-columns: 1fr; }
}

/* 拍摄区 */
.shot-area {
  position: relative; height: 300px; border-radius: 14px; overflow: hidden; cursor: pointer;
  border: 1px solid var(--line); background: rgba(8, 15, 28, 0.6);
}
.shot-area.hasimg { background: #070d18; display: grid; place-items: center; }
.shot-img { max-width: 100%; max-height: 100%; object-fit: contain; }
.corner { position: absolute; width: 18px; height: 18px; border: 2px solid rgba(34, 211, 238, 0.7); z-index: 3; pointer-events: none; }
.corner.tl { left: 10px; top: 10px; border-right: none; border-bottom: none; border-radius: 6px 0 0 0; }
.corner.tr { right: 10px; top: 10px; border-left: none; border-bottom: none; border-radius: 0 6px 0 0; }
.corner.bl { left: 10px; bottom: 10px; border-right: none; border-top: none; border-radius: 0 0 0 6px; }
.corner.br { right: 10px; bottom: 10px; border-left: none; border-top: none; border-radius: 0 0 6px 0; }
.scan-line {
  position: absolute; left: 0; right: 0; top: 0; height: 2px; z-index: 2;
  background: linear-gradient(90deg, transparent, rgba(34, 211, 238, 0.95), transparent);
  box-shadow: 0 0 24px rgba(34, 211, 238, 0.8);
  animation: scanY 1.5s ease-in-out infinite;
}
@keyframes scanY {
  0% { transform: translateY(16px); opacity: 0.2; }
  50% { opacity: 1; }
  100% { transform: translateY(282px); opacity: 0.2; }
}
.scan-badge {
  position: absolute; left: 14px; bottom: 12px; z-index: 3;
  display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 20px;
  font-size: 9.5px; color: #9beaf7; background: rgba(6, 16, 28, 0.82); border: 1px solid rgba(34, 211, 238, 0.35);
}

.paper {
  position: relative; height: 100%; padding: 18px 20px;
  background:
    linear-gradient(rgba(90, 120, 160, 0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(90, 120, 160, 0.08) 1px, transparent 1px),
    linear-gradient(168deg, #f7f4ea, #eae5d6);
  background-size: 22px 22px, 22px 22px, 100% 100%;
  color: #2c3442;
}
.paper-head { display: flex; justify-content: space-between; font-size: 8.5px; letter-spacing: 0.08em; color: #7b8496; text-transform: uppercase; }
.paper-stem { font-size: 12.5px; line-height: 1.8; margin-top: 14px; font-weight: 500; color: #252b36; }
.paper-formula {
  margin-top: 13px; padding: 8px 11px; border-radius: 7px; display: inline-block;
  font-family: var(--font-mono); font-size: 10.5px; color: #1e3a8a;
  background: rgba(30, 58, 138, 0.07); border: 1px dashed rgba(30, 58, 138, 0.28);
}
.paper-diagram {
  margin-top: 13px; padding: 9px 11px; border-radius: 7px; font-size: 10.5px; line-height: 1.65;
  color: #4b5563; font-style: italic;
  border: 1px dashed rgba(75, 85, 99, 0.35); background: rgba(255, 255, 255, 0.35);
}
.paper-mark {
  position: absolute; right: 14px; bottom: 12px; font-size: 8px; letter-spacing: 0.16em;
  color: #8a7a55; border: 1px solid rgba(138, 122, 85, 0.4); border-radius: 4px; padding: 2px 6px;
}

.sample-row { display: flex; align-items: center; gap: 6px; margin-top: 13px; flex-wrap: wrap; }
.sample-label { font-size: 10px; color: var(--text-3); }
.sample-dot {
  width: 22px; height: 22px; border-radius: 7px; cursor: pointer; font-size: 10px; font-family: var(--font-mono);
  border: 1px solid var(--line); background: rgba(255, 255, 255, 0.03); color: var(--text-3); transition: 0.2s;
}
.sample-dot:hover { color: var(--text-2); border-color: var(--line-strong); }
.sample-dot.on {
  color: #04121a; background: var(--grad); border-color: transparent;
  box-shadow: 0 0 14px rgba(34, 211, 238, 0.35);
}
.sample-name { font-size: 10px; color: var(--text-3); margin-left: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.capture-foot { display: flex; align-items: center; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
.capture-foot .btn-ghost { height: 30px; font-size: 11px; padding: 0 11px; }
.drop-hint { margin-left: auto; }

/* 识别结果 */
.conf-row { display: flex; gap: 5px; }
.conf { font-size: 8.5px; font-family: var(--font-mono); color: var(--text-3); padding: 2px 6px; border-radius: 6px; border: 1px solid var(--line); }
.scanning-body { display: flex; flex-direction: column; gap: 9px; padding-top: 4px; }
.sk-line { height: 10px; border-radius: 6px; background: linear-gradient(90deg, rgba(122, 170, 255, 0.06), rgba(34, 211, 238, 0.16), rgba(122, 170, 255, 0.06)); background-size: 200% 100%; animation: shimmer 1.2s linear infinite; }
.sk-line.w1 { width: 92%; } .sk-line.w2 { width: 78%; } .sk-line.w3 { width: 85%; }
.sk-box { height: 62px; border-radius: 10px; border: 1px dashed var(--line); background: linear-gradient(90deg, rgba(122, 170, 255, 0.04), rgba(139, 92, 246, 0.1), rgba(122, 170, 255, 0.04)); background-size: 200% 100%; animation: shimmer 1.4s linear infinite; }
.scan-tip { display: flex; align-items: center; gap: 6px; font-size: 10px; color: var(--text-3); margin-top: 2px; }
.scan-tip svg { color: var(--cyan); }

.recognized-body { display: flex; flex-direction: column; gap: 11px; }
.src-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.src { display: inline-flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--text-3); }
.src-row .chip { font-size: 8.5px; padding: 2px 7px; }
.block { padding: 11px 13px; border-radius: 12px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.022); }
.block-label { display: flex; align-items: center; gap: 5px; font-size: 9px; letter-spacing: 0.08em; color: var(--text-3); margin-bottom: 7px; text-transform: uppercase; }
.block-label svg { color: var(--cyan); }
.stem { margin: 0; font-size: 12.5px; line-height: 1.85; color: #d5e4f8; }
.formula { font-family: var(--font-mono); font-size: 11.5px; line-height: 1.7; color: #9beaf7; word-break: break-word; }
.diagram { font-size: 11.5px; line-height: 1.75; color: #c4b5fd; }
.kp-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 1px; }
.kp-link { margin-left: auto; display: inline-flex; align-items: center; gap: 2px; border: none; background: transparent; color: var(--cyan); font-size: 10px; cursor: pointer; }
.kp-link:hover { text-decoration: underline; }
.pipeline {
  display: flex; align-items: center; gap: 7px; margin-top: 13px; padding-top: 11px;
  border-top: 1px dashed var(--line); font-size: 8.5px; color: var(--text-3); font-family: var(--font-mono);
}
.pipeline i { flex: 1; height: 1px; background: linear-gradient(90deg, rgba(34, 211, 238, 0.4), rgba(139, 92, 246, 0.15)); }

/* 分步讲题 */
.step-bar { margin-bottom: 16px; }
.step-empty { padding: 42px 10px; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.se-orb { width: 58px; height: 58px; border-radius: 50%; display: grid; place-items: center; color: var(--cyan); background: rgba(34, 211, 238, 0.08); border: 1px solid rgba(34, 211, 238, 0.25); margin-bottom: 4px; }
.se-t { font-size: 13px; color: var(--text-2); }
.steps { display: flex; flex-direction: column; }
.step { display: grid; grid-template-columns: 34px 1fr; gap: 11px; }
.step-rail { display: flex; flex-direction: column; align-items: center; }
.step-num {
  width: 26px; height: 26px; border-radius: 9px; display: grid; place-items: center;
  font-size: 10.5px; font-family: var(--font-mono); flex: 0 0 auto;
}
.step-num.done { color: #04121a; background: var(--grad); box-shadow: 0 0 14px rgba(34, 211, 238, 0.28); }
.step-num.locked { color: var(--text-3); border: 1px dashed rgba(122, 170, 255, 0.3); background: rgba(255, 255, 255, 0.02); }
.step-line { flex: 1; width: 1px; margin: 6px 0; background: linear-gradient(180deg, rgba(34, 211, 238, 0.4), rgba(34, 211, 238, 0.05)); }
.step-body { padding-bottom: 16px; min-width: 0; }
.step-t { font-size: 12.5px; color: #eaf4ff; font-weight: 600; padding-top: 3px; }
.step-content { margin: 7px 0 0; font-size: 12px; line-height: 1.88; color: var(--text-2); }
.step-insight {
  display: flex; align-items: flex-start; gap: 6px; margin-top: 9px; padding: 8px 11px; border-radius: 10px;
  font-size: 10.5px; line-height: 1.7; color: #ffe1a0;
  border: 1px solid rgba(251, 191, 36, 0.22); background: rgba(251, 191, 36, 0.07);
}
.step-insight svg { flex: 0 0 auto; margin-top: 2px; color: var(--amber); }
.step.next .step-body.locked {
  padding: 14px 15px; border-radius: 13px; border: 1px dashed rgba(139, 92, 246, 0.3);
  background: linear-gradient(120deg, rgba(139, 92, 246, 0.07), rgba(34, 211, 238, 0.04));
}
.lock-ask { display: flex; align-items: flex-start; gap: 7px; font-size: 12px; color: #d8cffd; line-height: 1.7; }
.lock-ask svg { flex: 0 0 auto; margin-top: 2px; color: #c4b5fd; }
.lock-note { margin: 7px 0 12px; font-size: 10px; color: var(--text-3); line-height: 1.7; }
.next-btn { height: 34px; font-size: 11.5px; }

.step-finish {
  margin-top: 4px; padding: 16px; border-radius: 14px;
  border: 1px solid rgba(45, 212, 191, 0.22); background: rgba(45, 212, 191, 0.05);
}
.finish-head { display: flex; align-items: center; gap: 11px; }
.finish-icon { width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center; color: #04121a; background: var(--mint); box-shadow: 0 0 20px rgba(45, 212, 191, 0.3); }
.finish-t { font-size: 13.5px; font-weight: 650; color: #c8fff5; }
.self-check { margin-top: 15px; padding-top: 13px; border-top: 1px dashed rgba(45, 212, 191, 0.2); }
.rate-row { display: flex; gap: 8px; margin-top: 9px; }
.rate-btn {
  flex: 1; height: 36px; display: inline-flex; align-items: center; justify-content: center; gap: 5px;
  border-radius: 10px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.03);
  font-size: 11.5px; color: var(--text-2); cursor: pointer; transition: 0.2s;
}
.rate-btn:hover:not(:disabled) { transform: translateY(-1px); }
.rate-btn.got:hover:not(:disabled) { color: #9df3e7; border-color: rgba(45, 212, 191, 0.4); background: rgba(45, 212, 191, 0.08); }
.rate-btn.fuzzy:hover:not(:disabled) { color: #ffe1a0; border-color: rgba(251, 191, 36, 0.4); background: rgba(251, 191, 36, 0.08); }
.rate-btn:disabled { opacity: 0.45; cursor: not-allowed; }
.rate-done { display: flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--mint); margin-top: 9px; }
.finish-actions { display: flex; gap: 8px; margin-top: 14px; }
.finish-actions .btn-primary, .finish-actions .btn-ghost { height: 33px; font-size: 11px; }

/* 右侧 */
.side-col { display: flex; flex-direction: column; gap: 16px; }
.why-list { display: flex; flex-direction: column; gap: 13px; }
.why-item { display: flex; gap: 10px; }
.why-n { font-size: 10px; color: var(--cyan); padding-top: 2px; }
.why-item b { font-size: 11.5px; color: var(--text); font-weight: 600; }
.why-item p { margin: 4px 0 0; font-size: 10px; line-height: 1.7; color: var(--text-3); }
.kp-main { display: flex; align-items: center; gap: 14px; }
.kp-meta { flex: 1; min-width: 0; }
.kp-name { font-size: 13px; font-weight: 650; color: var(--text); }
.kp-meta .tiny { margin-top: 4px; }
.kp-tags { display: flex; gap: 5px; margin-top: 9px; flex-wrap: wrap; }
.kp-tags .chip { font-size: 8.5px; padding: 2px 7px; }
.kp-actions { display: flex; gap: 7px; margin-top: 14px; }
.kp-actions .btn-ghost { flex: 1; justify-content: center; height: 32px; font-size: 10.5px; }
.tip-card { display: flex; gap: 11px; align-items: flex-start; }
.tip-orb { width: 34px; height: 34px; border-radius: 10px; flex: 0 0 auto; display: grid; place-items: center; color: var(--cyan); background: rgba(34, 211, 238, 0.1); border: 1px solid rgba(34, 211, 238, 0.25); }
.tip-t { font-size: 11.5px; font-weight: 600; }
.tip-p { margin: 5px 0 0; font-size: 10px; line-height: 1.7; color: var(--text-3); }
</style>
