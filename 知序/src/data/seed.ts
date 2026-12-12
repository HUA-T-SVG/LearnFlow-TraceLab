import type {
  AiUsage, AppSettings, Attempt, Chunk, DailyStat, Flashcard, GroupMember, KnowledgeEdge,
  KnowledgePoint, Material, PlanTask, Profile, Question, ReviewLog, StudyPlan, Subject, ChatMessage
} from '@/types'

const DAY = 86400000
const pad = (n: number) => String(n).padStart(2, '0')
export const fmtDate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const todayStr = () => fmtDate(new Date())
export const addDays = (n: number, base = new Date()) => new Date(base.getTime() + n * DAY)
export const dateStr = (n: number) => fmtDate(addDays(n))
export const hoursFromNow = (h: number) => new Date(Date.now() + h * 3600000).toISOString()
export const daysFromNow = (d: number) => addDays(d).toISOString()

export function createProfile(): Profile {
  return {
    name: '林知序',
    avatar: '知',
    school: '南京理工大学 · 计算机学院',
    target: '2027 考研 · 408 计算机学科专业基础',
    examDate: dateStr(18),
    dailyMinutes: 90,
    level: 3,
    streak: 12,
    joinedAt: dateStr(-96),
    totalDays: 96
  }
}

export const subject: Subject = {
  id: 'sub-ds',
  name: '数据结构与算法',
  short: '数据结构',
  color: '#22d3ee',
  examWeight: 1
}

export const knowledgePoints: KnowledgePoint[] = [
  { id: 'ch-intro', name: '绪论与复杂度', parentId: '', level: 1, chapter: '绪论', summary: '算法分析的语言：用渐近记号描述时间与空间的增长量级。', difficulty: 0.4, mastery: 0.8, importance: 0.72, pages: [8, 20] },
  { id: 'kp-bigo', name: '时间复杂度分析', parentId: 'ch-intro', level: 3, chapter: '绪论', summary: '通过统计基本语句执行次数，用大 O 记号刻画增长上界。', difficulty: 0.5, mastery: 0.86, importance: 0.9, pages: [12, 15] },
  { id: 'kp-asym', name: '渐进记号 O / Ω / Θ', parentId: 'ch-intro', level: 3, chapter: '绪论', summary: '上界、下界与紧确界，判断函数是否同阶。', difficulty: 0.45, mastery: 0.72, importance: 0.55, pages: [14] },
  { id: 'kp-space', name: '空间复杂度与原地算法', parentId: 'ch-intro', level: 3, chapter: '绪论', summary: '统计辅助空间，递归算法需计入调用栈深度。', difficulty: 0.42, mastery: 0.62, importance: 0.6, pages: [16] },

  { id: 'ch-linear', name: '线性表', parentId: '', level: 1, chapter: '线性表', summary: '最基础的数据组织方式，顺序与链式两种存储结构。', difficulty: 0.45, mastery: 0.67, importance: 0.86, pages: [24, 58] },
  { id: 'kp-seqlist', name: '顺序表', parentId: 'ch-linear', level: 3, chapter: '线性表', summary: '连续存储、随机访问 O(1)，插入删除平均 O(n)。', difficulty: 0.4, mastery: 0.8, importance: 0.8, pages: [30] },
  { id: 'kp-linked', name: '单链表', parentId: 'ch-linear', level: 3, chapter: '线性表', summary: '指针链接的离散存储，插入删除 O(1)，查找 O(n)。', difficulty: 0.55, mastery: 0.64, importance: 0.9, pages: [42] },
  { id: 'kp-dlinked', name: '双链表与循环链表', parentId: 'ch-linear', level: 3, chapter: '线性表', summary: '双向指针与首尾相连，注意指针修改顺序。', difficulty: 0.6, mastery: 0.46, importance: 0.65, pages: [52] },

  { id: 'ch-stack', name: '栈与队列', parentId: '', level: 1, chapter: '栈与队列', summary: '受限线性表，分别对应 LIFO 与 FIFO，是算法的重要工具。', difficulty: 0.5, mastery: 0.58, importance: 0.82, pages: [62, 92] },
  { id: 'kp-stack', name: '栈及其应用', parentId: 'ch-stack', level: 3, chapter: '栈与队列', summary: '括号匹配、递归、DFS 的底层结构，出栈序列计数为卡特兰数。', difficulty: 0.5, mastery: 0.72, importance: 0.75, pages: [64] },
  { id: 'kp-queue', name: '队列与循环队列', parentId: 'ch-stack', level: 3, chapter: '栈与队列', summary: 'FIFO 结构，循环队列需牺牲单元区分队空队满。', difficulty: 0.55, mastery: 0.52, importance: 0.7, pages: [78] },
  { id: 'kp-expr', name: '表达式求值', parentId: 'ch-stack', level: 3, chapter: '栈与队列', summary: '中缀转后缀与后缀求值，运算符栈与操作数栈协作。', difficulty: 0.62, mastery: 0.38, importance: 0.6, pages: [86] },

  { id: 'ch-tree', name: '树与二叉树', parentId: '', level: 1, chapter: '树', summary: '层次结构的核心，遍历、性质与最优编码。', difficulty: 0.6, mastery: 0.47, importance: 0.95, pages: [98, 158] },
  { id: 'kp-btree-prop', name: '二叉树性质', parentId: 'ch-tree', level: 3, chapter: '树', summary: 'n0=n2+1、层次结点数上界与完全二叉树编号规律。', difficulty: 0.55, mastery: 0.68, importance: 0.9, pages: [104] },
  { id: 'kp-traverse', name: '遍历与线索二叉树', parentId: 'ch-tree', level: 3, chapter: '树', summary: '先中后序遍历、序列还原与线索化。', difficulty: 0.65, mastery: 0.5, importance: 0.85, pages: [114] },
  { id: 'kp-huffman', name: '哈夫曼树与编码', parentId: 'ch-tree', level: 3, chapter: '树', summary: '带权路径长度最小的二叉树，前缀编码。', difficulty: 0.6, mastery: 0.34, importance: 0.7, pages: [130] },
  { id: 'kp-avl', name: '二叉排序树与平衡树', parentId: 'ch-tree', level: 3, chapter: '树', summary: 'BST 有序性、AVL 平衡因子与四种旋转。', difficulty: 0.72, mastery: 0.28, importance: 0.8, pages: [142] },

  { id: 'ch-graph', name: '图', parentId: '', level: 1, chapter: '图', summary: '最复杂也最高频的章节：存储、遍历、生成树与最短路。', difficulty: 0.75, mastery: 0.33, importance: 1, pages: [160, 232] },
  { id: 'kp-graph-store', name: '图的存储结构', parentId: 'ch-graph', level: 3, chapter: '图', summary: '邻接矩阵与邻接表的空间、度与适用场景。', difficulty: 0.55, mastery: 0.58, importance: 0.7, pages: [168] },
  { id: 'kp-graph-traverse', name: '图的遍历 DFS / BFS', parentId: 'ch-graph', level: 3, chapter: '图', summary: 'DFS 用栈/递归，BFS 用队列，可判定连通与无权最短路。', difficulty: 0.68, mastery: 0.44, importance: 0.8, pages: [178] },
  { id: 'kp-mst', name: '最小生成树 Prim / Kruskal', parentId: 'ch-graph', level: 3, chapter: '图', summary: 'Prim 适合稠密图，Kruskal 用并查集适合稀疏图。', difficulty: 0.68, mastery: 0.26, importance: 0.75, pages: [192] },
  { id: 'kp-sp', name: '最短路径 Dijkstra / Floyd', parentId: 'ch-graph', level: 3, chapter: '图', summary: '单源贪心与多源动态规划，负权边是边界条件。', difficulty: 0.78, mastery: 0.2, importance: 0.9, pages: [208] },
  { id: 'kp-topo', name: '拓扑排序与关键路径', parentId: 'ch-graph', level: 3, chapter: '图', summary: 'DAG 线性化与 AOE 网最长路径，入度与最早最迟时间。', difficulty: 0.75, mastery: 0.16, importance: 0.7, pages: [222] },

  { id: 'ch-search', name: '查找', parentId: '', level: 1, chapter: '查找', summary: '从有序表到散列与多路平衡树，核心是平均查找长度。', difficulty: 0.58, mastery: 0.51, importance: 0.82, pages: [236, 272] },
  { id: 'kp-binsearch', name: '顺序与折半查找', parentId: 'ch-search', level: 3, chapter: '查找', summary: '折半查找判定树与 ⌊log₂n⌋+1 次比较上界。', difficulty: 0.5, mastery: 0.7, importance: 0.8, pages: [240] },
  { id: 'kp-hash', name: '散列表', parentId: 'ch-search', level: 3, chapter: '查找', summary: '散列函数、冲突处理与装填因子。', difficulty: 0.6, mastery: 0.48, importance: 0.75, pages: [254] },
  { id: 'kp-btree', name: 'B 树与 B+ 树', parentId: 'ch-search', level: 3, chapter: '查找', summary: '多路平衡查找树，B+ 树叶子链表适合范围查询。', difficulty: 0.7, mastery: 0.24, importance: 0.6, pages: [266] },

  { id: 'ch-sort', name: '排序', parentId: '', level: 1, chapter: '排序', summary: '八大排序的时间、空间、稳定性与适用场景。', difficulty: 0.62, mastery: 0.43, importance: 0.95, pages: [276, 326] },
  { id: 'kp-insert', name: '插入排序与希尔排序', parentId: 'ch-sort', level: 3, chapter: '排序', summary: '基本有序时插入最优，希尔以增量分组提升效率。', difficulty: 0.5, mastery: 0.6, importance: 0.7, pages: [278] },
  { id: 'kp-quick', name: '交换排序与快速排序', parentId: 'ch-sort', level: 3, chapter: '排序', summary: '分治划分，平均 O(n log n)，最坏 O(n²)。', difficulty: 0.7, mastery: 0.4, importance: 0.9, pages: [292] },
  { id: 'kp-select', name: '选择排序与堆排序', parentId: 'ch-sort', level: 3, chapter: '排序', summary: '建堆 O(n)，整体 O(n log n)，空间 O(1)。', difficulty: 0.68, mastery: 0.3, importance: 0.8, pages: [304] },
  { id: 'kp-merge', name: '归并与基数排序', parentId: 'ch-sort', level: 3, chapter: '排序', summary: '归并稳定但需 O(n) 辅助空间，基数按位分配收集。', difficulty: 0.58, mastery: 0.36, importance: 0.6, pages: [316] },

  { id: 'ch-string', name: '串与数组', parentId: '', level: 1, chapter: '串与数组', summary: '字符串匹配与矩阵压缩，是 408 中“看着简单、算起来易错”的章节。', difficulty: 0.5, mastery: 0.42, importance: 0.65, pages: [100, 122] },
  { id: 'kp-kmp', name: 'KMP 与 next 数组', parentId: 'ch-string', level: 3, chapter: '串与数组', summary: '利用模式串自身的前后缀信息，失配时主串指针不回溯，最坏 O(n+m)。', difficulty: 0.62, mastery: 0.22, importance: 0.72, pages: [116] },
  { id: 'kp-matrix', name: '特殊矩阵压缩存储', parentId: 'ch-string', level: 3, chapter: '串与数组', summary: '对称、三角、对角矩阵的下标映射与压缩地址计算。', difficulty: 0.5, mastery: 0.38, importance: 0.55, pages: [102] },
  { id: 'kp-sparse', name: '稀疏矩阵与广义表', parentId: 'ch-string', level: 3, chapter: '串与数组', summary: '三元组表、十字链表与广义表的表头表尾运算。', difficulty: 0.52, mastery: 0.3, importance: 0.45, pages: [108] },

  { id: 'kp-staticlink', name: '静态链表', parentId: 'ch-linear', level: 3, chapter: '线性表', summary: '用数组下标模拟指针，插入删除不改动数据位置，适合不支持指针的语言。', difficulty: 0.45, mastery: 0.42, importance: 0.4, pages: [38] },
  { id: 'kp-deque', name: '双端队列', parentId: 'ch-stack', level: 3, chapter: '栈与队列', summary: '两端都可插入删除的受限线性表，可组合出栈与队列的行为。', difficulty: 0.5, mastery: 0.46, importance: 0.5, pages: [70] },
  { id: 'kp-thread', name: '线索二叉树', parentId: 'ch-tree', level: 3, chapter: '树', summary: '利用空指针存放遍历前驱/后继线索，使遍历无需栈且可快速找前驱后继。', difficulty: 0.55, mastery: 0.33, importance: 0.55, pages: [120] },
  { id: 'kp-forest', name: '树与森林 · 并查集', parentId: 'ch-tree', level: 3, chapter: '树', summary: '左孩子右兄弟表示法、树与森林遍历，以及并查集的路径压缩与按秩合并。', difficulty: 0.55, mastery: 0.4, importance: 0.6, pages: [136] },
  { id: 'kp-connect', name: '图的连通性与生成树', parentId: 'ch-graph', level: 3, chapter: '图', summary: '连通分量、生成树与关节点：判断图是否连通以及最少边数。', difficulty: 0.48, mastery: 0.42, importance: 0.5, pages: [186] },
  { id: 'kp-critical', name: '关键路径', parentId: 'ch-graph', level: 3, chapter: '图', summary: 'AOE 网中最长路径决定工期，通过最早/最迟时间求关键活动。', difficulty: 0.78, mastery: 0.18, importance: 0.75, pages: [226] },
  { id: 'kp-block', name: '分块查找', parentId: 'ch-search', level: 3, chapter: '查找', summary: '块间有序、块内可无序，索引表定位块后顺序查找，性能介于顺序与折半之间。', difficulty: 0.45, mastery: 0.44, importance: 0.5, pages: [248] },
  { id: 'kp-external', name: '外部排序 · 多路归并', parentId: 'ch-sort', level: 3, chapter: '排序', summary: '多路归并减少 I/O 趟数，败者树降低 k 路选择最小值的比较次数。', difficulty: 0.7, mastery: 0.24, importance: 0.6, pages: [322] }
]

const contains: KnowledgeEdge[] = knowledgePoints
  .filter(k => k.level === 3)
  .map(k => ({ from: k.parentId, to: k.id, relation: 'contains' as const }))

const prereq: KnowledgeEdge[] = [
  ['kp-bigo', 'kp-asym'], ['kp-bigo', 'kp-space'], ['kp-bigo', 'kp-seqlist'],
  ['kp-seqlist', 'kp-linked'], ['kp-linked', 'kp-dlinked'],
  ['kp-linked', 'kp-stack'], ['kp-seqlist', 'kp-queue'], ['kp-stack', 'kp-expr'], ['kp-queue', 'kp-graph-traverse'],
  ['kp-btree-prop', 'kp-traverse'], ['kp-traverse', 'kp-huffman'], ['kp-traverse', 'kp-avl'],
  ['kp-graph-store', 'kp-graph-traverse'], ['kp-graph-traverse', 'kp-mst'], ['kp-graph-traverse', 'kp-sp'],
  ['kp-graph-traverse', 'kp-topo'], ['kp-graph-store', 'kp-topo'], ['kp-binsearch', 'kp-btree'],
  ['kp-seqlist', 'kp-insert'], ['kp-btree-prop', 'kp-select'], ['kp-select', 'kp-merge'], ['kp-stack', 'kp-quick'],
  ['kp-bigo', 'kp-quick'], ['kp-bigo', 'kp-hash'], ['kp-bigo', 'kp-binsearch'], ['kp-seqlist', 'kp-binsearch'],
  ['kp-bigo', 'kp-graph-store'], ['kp-seqlist', 'kp-graph-store'], ['kp-linked', 'kp-graph-store'],
  ['kp-seqlist', 'kp-staticlink'], ['kp-linked', 'kp-staticlink'], ['kp-queue', 'kp-deque'], ['kp-stack', 'kp-deque'],
  ['kp-traverse', 'kp-thread'], ['kp-traverse', 'kp-forest'], ['kp-btree-prop', 'kp-forest'],
  ['kp-graph-traverse', 'kp-connect'], ['kp-graph-store', 'kp-connect'], ['kp-topo', 'kp-critical'],
  ['kp-seqlist', 'kp-block'], ['kp-binsearch', 'kp-block'], ['kp-merge', 'kp-external'],
  ['kp-bigo', 'kp-kmp'], ['kp-seqlist', 'kp-kmp'], ['kp-seqlist', 'kp-matrix'], ['kp-seqlist', 'kp-sparse']
].map(([from, to]) => ({ from, to, relation: 'prerequisite' as const }))

const contrast: KnowledgeEdge[] = [
  { from: 'kp-seqlist', to: 'kp-linked', relation: 'contrast' },
  { from: 'kp-quick', to: 'kp-merge', relation: 'contrast' },
  { from: 'kp-hash', to: 'kp-binsearch', relation: 'parallel' }
]

export const knowledgeEdges: KnowledgeEdge[] = [...contains, ...prereq, ...contrast]

export const materials: Material[] = [
  { id: 'm1', subjectId: 'sub-ds', title: '数据结构（C 语言版）· 第 4 版', type: 'pdf', author: '严蔚敏 / 吴伟民', size: '28.6 MB', pages: 326, parseStatus: 2, progress: 100, chunkCount: 386, tags: ['教材', '核心', '已向量化'], uploadedAt: dateStr(-6) },
  { id: 'm2', subjectId: 'sub-ds', title: '王道考研 408 数据结构讲义', type: 'pdf', author: '王道论坛', size: '12.4 MB', pages: 214, parseStatus: 2, progress: 100, chunkCount: 247, tags: ['讲义', '考纲对齐'], uploadedAt: dateStr(-5) },
  { id: 'm3', subjectId: 'sub-ds', title: '近五年 408 真题分类汇编', type: 'pdf', author: '自整理', size: '8.9 MB', pages: 96, parseStatus: 2, progress: 100, chunkCount: 118, tags: ['真题', '高频考点'], uploadedAt: dateStr(-3) },
  { id: 'm4', subjectId: 'sub-ds', title: '课堂笔记 · 图论专题', type: 'md', author: '林知序', size: '64 KB', pages: 12, parseStatus: 2, progress: 100, chunkCount: 9, tags: ['笔记', '手写转写'], uploadedAt: dateStr(-2) },
  { id: 'm5', subjectId: 'sub-ds', title: '网课回放 · 排序算法精讲', type: 'video', author: '慕课网', size: '1.2 GB', pages: 0, parseStatus: 1, progress: 62, chunkCount: 0, tags: ['视频', '语音转写中'], uploadedAt: dateStr(0) }
]

export const chunks: Chunk[] = [
  { id: 'c1', materialId: 'm1', page: 12, pageTo: 15, heading: '第1章 › 1.2 算法复杂度', content: '算法的时间复杂度是问题规模 n 的函数 T(n) 的数量级。大 O 记号 O(f(n)) 表示存在正常数 c 和 n₀，使得当 n≥n₀ 时 T(n)≤c·f(n)。分析时只保留最高阶项并忽略系数。例如三重循环若每层均与 n 相关，则为 O(n³)；若外层执行 n 次、内层每次以 2 倍增长，则内层执行 ⌊log₂n⌋+1 次，总复杂度为 O(n log n)。常见阶从低到高为 O(1) < O(log n) < O(n) < O(n log n) < O(n²) < O(n³) < O(2ⁿ) < O(n!)。', kpIds: ['kp-bigo'] },
  { id: 'c2', materialId: 'm1', page: 14, heading: '第1章 › 1.2 渐进记号', content: 'Ω 记号给出渐近下界，Θ 记号表示同阶的紧确界。若 T(n)=3n²+2n+1，则 T(n)=O(n²)、T(n)=Ω(n²)、T(n)=Θ(n²) 同时成立。考题中常要求判断两个函数是否同阶，例如 n log n 与 log(n!) 同阶。', kpIds: ['kp-asym'] },
  { id: 'c3', materialId: 'm2', page: 21, heading: '第1章 › 复杂度专题', content: '空间复杂度 S(n) 衡量算法除输入外额外占用的存储空间。原地算法指辅助空间为 O(1)。递归算法的空间复杂度至少为递归深度，例如二叉树中序遍历的递归实现最坏空间为 O(h)，h 为树高。斐波那契递归因重复计算，时间 O(2ⁿ)、空间 O(n)。', kpIds: ['kp-space'] },
  { id: 'c4', materialId: 'm1', page: 30, heading: '第2章 › 2.2 顺序表', content: '顺序表在第 i 个位置插入元素需将第 i 至第 n 个元素后移一位，平均移动次数为 n/2；删除第 i 个元素平均移动 (n-1)/2 次。因此插入删除平均时间复杂度 O(n)，按下标访问 O(1)。顺序表适合查询多、增删少的场景。', kpIds: ['kp-seqlist'] },
  { id: 'c5', materialId: 'm1', page: 42, heading: '第2章 › 2.3 单链表', content: '单链表插入与删除在已知前驱指针时只需修改指针，时间复杂度 O(1)；但按序号查找需从头遍历，O(n)。头插法建立链表得到逆序，尾插法得到正序。反转链表可用三指针迭代：pre、cur、next，逐个把 cur->next 指向 pre，最后返回 pre。', kpIds: ['kp-linked'] },
  { id: 'c6', materialId: 'm1', page: 52, heading: '第2章 › 2.4 双链表', content: '双链表结点含 prior 与 next 两个指针，删除结点 p 时需执行 p->prior->next=p->next 与 p->next->prior=p->prior。循环链表尾结点的 next 指向头结点，判空条件为 head->next==head。带尾指针的循环单链表可在 O(1) 时间完成表头插入与表尾插入。', kpIds: ['kp-dlinked'] },
  { id: 'c7', materialId: 'm1', page: 64, heading: '第3章 › 3.1 栈', content: '栈是后进先出（LIFO）的线性表，只在栈顶插入和删除。顺序栈用 top 指示栈顶位置，入栈先判满、出栈先判空。栈的典型应用包括括号匹配、表达式求值、递归调用与深度优先搜索。n 个不同元素入栈，合法的出栈序列数量为卡特兰数 C(2n,n)/(n+1)。', kpIds: ['kp-stack'] },
  { id: 'c8', materialId: 'm1', page: 78, heading: '第3章 › 3.2 循环队列', content: '循环队列用数组 Q[0..MaxSize-1] 存储，front 指向队头元素，rear 指向队尾元素的下一个位置。为区分队空与队满，通常牺牲一个存储单元：队空条件 front==rear，队满条件 (rear+1)%MaxSize==front。队列长度为 (rear-front+MaxSize)%MaxSize。', kpIds: ['kp-queue'] },
  { id: 'c9', materialId: 'm2', page: 74, heading: '第3章 › 表达式求值', content: '中缀表达式转后缀表达式时，遇到操作数直接输出；遇到运算符，弹出栈中优先级不低于它的运算符后再入栈；左括号直接入栈，右括号弹出直到左括号。后缀表达式求值时，遇操作数入栈，遇运算符弹出两个操作数运算后压回，最终栈中唯一元素即结果。', kpIds: ['kp-expr'] },
  { id: 'c10', materialId: 'm1', page: 104, heading: '第5章 › 5.1 二叉树性质', content: '二叉树第 i 层至多有 2^(i-1) 个结点，深度为 k 的二叉树至多有 2^k-1 个结点。对任意非空二叉树，若叶子结点数为 n0、度为 2 的结点数为 n2，则 n0=n2+1。完全二叉树中，若结点按层序从 1 编号，则结点 i 的左孩子为 2i、右孩子为 2i+1，父结点为 ⌊i/2⌋。', kpIds: ['kp-btree-prop'] },
  { id: 'c11', materialId: 'm1', page: 114, heading: '第5章 › 5.3 遍历', content: '二叉树遍历按根访问次序分为先序（根左右）、中序（左根右）、后序（左右根）。已知中序序列与先序（或后序）序列可唯一确定二叉树；仅知先序与后序不能唯一确定。中序遍历二叉排序树可得到递增序列。线索二叉树利用空指针域存放前驱后继，使遍历无需栈。', kpIds: ['kp-traverse'] },
  { id: 'c12', materialId: 'm1', page: 130, heading: '第5章 › 5.6 哈夫曼树', content: '哈夫曼树是带权路径长度 WPL 最小的二叉树。构造时每次从森林中选取权值最小的两棵树合并，新结点权值为两者之和，重复直到只剩一棵树。n 个叶子的哈夫曼树共有 2n-1 个结点，不存在度为 1 的结点。哈夫曼编码是前缀编码，字符出现频率越高编码越短。', kpIds: ['kp-huffman'] },
  { id: 'c13', materialId: 'm1', page: 142, heading: '第5章 › 5.7 平衡二叉树', content: '二叉排序树的中序遍历有序，查找、插入、删除平均 O(log n)，但退化为单支树时最坏 O(n)。平衡二叉树（AVL）要求任意结点左右子树高度差绝对值不超过 1。插入后失衡分为 LL、RR、LR、RL 四种情形，分别通过单旋转或双旋转恢复平衡。', kpIds: ['kp-avl'] },
  { id: 'c14', materialId: 'm1', page: 168, heading: '第6章 › 6.1 图的存储', content: '图的存储常用邻接矩阵与邻接表。邻接矩阵适合稠密图，空间 O(n²)，判断两点是否相邻 O(1)；邻接表适合稀疏图，空间 O(n+e)，遍历某顶点所有邻接点效率高。无向图邻接矩阵对称，第 i 行非零元素个数为顶点 i 的度；有向图第 i 行之和为出度、第 i 列之和为入度。', kpIds: ['kp-graph-store'] },
  { id: 'c15', materialId: 'm1', page: 178, heading: '第6章 › 6.2 图的遍历', content: '深度优先搜索（DFS）类似树的先序遍历，借助递归或栈实现，时间复杂度：邻接矩阵 O(n²)，邻接表 O(n+e)。广度优先搜索（BFS）借助队列逐层扩展，可求无权图单源最短路径。DFS 与 BFS 均可用于判断图的连通性。', kpIds: ['kp-graph-traverse'] },
  { id: 'c16', materialId: 'm1', page: 192, heading: '第6章 › 6.3 最小生成树', content: '最小生成树是连通带权无向图中边权之和最小的生成树，含 n 个顶点、n-1 条边。Prim 算法从任一顶点出发，每次选择连接已选集合与未选集合的最小边，时间复杂度 O(n²)，适合稠密图。Kruskal 算法按边权从小到大选取，用并查集判断是否成环，时间复杂度 O(e log e)，适合稀疏图。', kpIds: ['kp-mst'] },
  { id: 'c17', materialId: 'm1', page: 208, heading: '第6章 › 6.4 最短路径', content: 'Dijkstra 算法求单源最短路径，每次从未确定集合中选出距离最小的顶点并松弛其邻接边，时间复杂度 O(n²)，不适用于含负权边的图。Floyd 算法求任意两点间最短路径，三重循环依次枚举中间点，时间复杂度 O(n³)，允许负权边但不允许负权回路。', kpIds: ['kp-sp'] },
  { id: 'c18', materialId: 'm2', page: 186, heading: '第6章 › 拓扑排序', content: '拓扑排序对有向无环图（DAG）的顶点排成线性序列，使每条有向边从前指向后。做法是反复输出入度为 0 的顶点并删除其出边；若输出的顶点数小于总数，则图中存在环。AOE 网中，从源点到汇点的最长路径为关键路径，关键路径上的活动为关键活动。', kpIds: ['kp-topo'] },
  { id: 'c19', materialId: 'm1', page: 240, heading: '第7章 › 7.2 折半查找', content: '折半查找要求线性表有序且顺序存储。每次比较后区间缩小一半，查找成功时比较次数不超过 ⌊log₂n⌋+1，时间复杂度 O(log n)。折半查找的判定树是一棵平衡二叉树，查找失败时的比较次数等于判定树的高度。', kpIds: ['kp-binsearch'] },
  { id: 'c20', materialId: 'm1', page: 254, heading: '第7章 › 7.3 散列表', content: '散列表通过散列函数把关键字映射到存储位置，理想情况下查找 O(1)。冲突处理方法分为开放定址法（线性探测、平方探测）与链地址法。装填因子 α=表中记录数/散列表长度，α 越大冲突越多，查找效率越低。线性探测容易产生堆积现象。', kpIds: ['kp-hash'] },
  { id: 'c21', materialId: 'm1', page: 266, heading: '第7章 › 7.4 B 树', content: 'B 树是一种平衡的多路查找树，m 阶 B 树每个结点至多 m 棵子树、m-1 个关键字，除根外每个结点至少 ⌈m/2⌉ 棵子树。B+ 树将全部关键字存放在叶子结点并按顺序链接，非叶结点仅作索引，因此更适合范围查询与磁盘存储。', kpIds: ['kp-btree'] },
  { id: 'c22', materialId: 'm1', page: 278, heading: '第8章 › 8.2 插入排序', content: '直接插入排序每次将一个记录插入前面已排好序的子序列，平均与最坏时间复杂度 O(n²)，最好 O(n)，稳定。希尔排序按增量分组进行插入排序，增量逐步缩小到 1，平均时间复杂度约 O(n^1.3)，不稳定。', kpIds: ['kp-insert'] },
  { id: 'c23', materialId: 'm1', page: 292, heading: '第8章 › 8.3 快速排序', content: '快速排序每趟选择枢轴，将序列划分为小于枢轴与大于枢轴两部分，再递归处理。平均时间复杂度 O(n log n)，最坏（序列基本有序且取首元素为枢轴）为 O(n²)，空间复杂度平均 O(log n)。快排不稳定。优化方法包括三数取中、随机枢轴与小规模切换插入排序。', kpIds: ['kp-quick'] },
  { id: 'c24', materialId: 'm1', page: 304, heading: '第8章 › 8.4 堆排序', content: '简单选择排序每趟选出最小元素放到前面，比较次数固定为 n(n-1)/2，时间复杂度 O(n²)，不稳定。堆排序利用大根堆反复输出堆顶并调整，建堆时间 O(n)，整体 O(n log n)，空间 O(1)，不稳定。升序排序使用大根堆。', kpIds: ['kp-select'] },
  { id: 'c25', materialId: 'm1', page: 316, heading: '第8章 › 8.5 归并排序', content: '归并排序将序列不断二分，再两两合并有序子序列，时间复杂度 O(n log n)，空间复杂度 O(n)，稳定。基数排序按低位到高位依次分配与收集，时间复杂度 O(d(n+r))，稳定，适合关键字位数较少且可分解的场景。', kpIds: ['kp-merge'] },
  { id: 'c26', materialId: 'm3', page: 18, heading: '2023 真题 › 第41题', content: '2023 年 408 真题第 41 题：给定一个带头结点的单链表，设计算法将其就地逆置，要求空间复杂度 O(1)。标准解法为三指针迭代：pre 置空，cur 指向首元结点，循环中先用 next 暂存 cur 的后继，再令 cur->next=pre，pre=cur，cur=next，最后令头结点指向 pre。时间复杂度 O(n)，空间 O(1)。', kpIds: ['kp-linked'] },
  { id: 'c27', materialId: 'm3', page: 26, heading: '2022 真题 › 第42题', content: '2022 年 408 真题第 42 题：判断一棵二叉树是否为完全二叉树。可借助层序遍历：将结点（含空孩子）入队，遇到第一个空结点后，若队列中后续仍有非空结点，则不是完全二叉树；否则是完全二叉树。时间复杂度 O(n)，空间 O(n)。', kpIds: ['kp-traverse', 'kp-queue'] },
  { id: 'c28', materialId: 'm3', page: 34, heading: '2021 真题 › 综合题', content: '2021 年 408 真题：已知一个带权连通图，要求求最小生成树并说明 Prim 与 Kruskal 的适用场景。Prim 从顶点集合出发，适合稠密图，复杂度 O(n²)；Kruskal 按边权排序并用并查集判环，适合稀疏图，复杂度 O(e log e)。两种算法均得到 n-1 条边。', kpIds: ['kp-mst'] },
  { id: 'c29', materialId: 'm4', page: 6, heading: '图论笔记 › Dijkstra 手算', content: 'Dijkstra 手算步骤：初始化 dist[源点]=0，其余为 ∞；每轮从未确定的顶点中选择 dist 最小者加入确定集合 S；用该顶点松弛所有邻接点的 dist；重复 n 次。手算时画表格，每轮记录 S、dist 与 via 前驱，最后回溯得到路径。负权边会破坏“已确定顶点距离不会再变小”的贪心前提。', kpIds: ['kp-sp'] },
  { id: 'c30', materialId: 'm4', page: 9, heading: '图论笔记 › Floyd 迭代', content: 'Floyd 矩阵迭代：初始化邻接矩阵 A，对角线为 0，无边为 ∞。依次令 k=1..n 作为中间点，若 A[i][k]+A[k][j]<A[i][j] 则更新。三重循环结束后 A[i][j] 即最短距离。记录 path 矩阵可还原路径。允许负权边，但存在负权回路时最短路径无意义。', kpIds: ['kp-sp'] },
  { id: 'c31', materialId: 'm1', page: 116, heading: '第4章 › 4.3 KMP 算法', content: 'KMP 的核心是 next 数组：next[j] 表示模式串前 j-1 个字符的最长相等前后缀长度。失配时令 j=next[j]，主串指针 i 不回溯，因此最坏时间复杂度为 O(n+m)。求 next 的过程本质上是模式串与自身做匹配。', kpIds: ['kp-kmp'] },
  { id: 'c32', materialId: 'm1', page: 102, heading: '第4章 › 4.1 特殊矩阵', content: 'n 阶对称矩阵只存下三角（含对角线）共 n(n+1)/2 个元素；按行优先压缩到一维数组（下标从 1 开始）时，a[i][j]（i≥j）对应 k=i(i-1)/2+j。上三角元素利用对称性取 a[j][i]。三角矩阵还需额外保存常数项。', kpIds: ['kp-matrix'] },
  { id: 'c33', materialId: 'm1', page: 108, heading: '第4章 › 4.2 稀疏矩阵', content: '稀疏矩阵的非零元素很少，常用三元组（行、列、值）表存储；转置可按列扫描，也可用快速转置：先统计每列非零个数与起始位置，再一次扫描放入目标位置，时间复杂度从 O(mn) 降到 O(nnz)。', kpIds: ['kp-sparse'] },
  { id: 'c34', materialId: 'm1', page: 38, heading: '第2章 › 2.3 静态链表', content: '静态链表用数组实现链式存储：每个结点含 data 与 next（存放下一个结点的数组下标），用 0 表示空指针。插入删除只改下标，不需移动元素，但需要预先分配固定空间；它适合不支持指针的程序设计语言。', kpIds: ['kp-staticlink'] },
  { id: 'c35', materialId: 'm2', page: 70, heading: '第3章 › 双端队列', content: '双端队列允许在队头与队尾两端插入和删除；若只允许一端插入、两端删除，称为输入受限双端队列。栈和队列都可以看作双端队列的特例，408 常考给定输入序列判断输出序列的合法性。', kpIds: ['kp-deque'] },
  { id: 'c36', materialId: 'm1', page: 120, heading: '第6章 › 6.3 线索二叉树', content: '线索二叉树把结点中的空指针改为指向前驱或后继的线索，并用标志位区分孩子指针与线索。中序线索化后可在 O(1) 空间、不借助栈的情况下完成中序遍历，也能快速求前驱与后继。', kpIds: ['kp-thread'] },
  { id: 'c37', materialId: 'm1', page: 136, heading: '第6章 › 6.4 树与森林', content: '树转二叉树采用“左孩子右兄弟”：每个结点的左指针指向第一个孩子，右指针指向下一个兄弟；森林中每棵树的根可视为兄弟依次相连。并查集用双亲表示法，find 路径压缩与 union 按秩合并后单次操作近似 O(1)。', kpIds: ['kp-forest'] },
  { id: 'c38', materialId: 'm1', page: 186, heading: '第7章 › 7.2 图的连通性', content: '无向图若任意两顶点间都有路径则连通；n 个顶点的连通图至少有 n-1 条边，恰好 n-1 条边且连通时是一棵树。非连通图的极大连通子图称为连通分量，可用 DFS/BFS 统计个数。', kpIds: ['kp-connect'] },
  { id: 'c39', materialId: 'm1', page: 226, heading: '第7章 › 7.5 关键路径', content: 'AOE 网中，事件最早发生时间 ve 按拓扑序取前驱最大值，最迟发生时间 vl 按逆拓扑序取后继最小值；活动的最早开始 e 与最迟开始 l 相等时为关键活动，关键活动构成关键路径，其长度即完成工程的最短时间。', kpIds: ['kp-critical'] },
  { id: 'c40', materialId: 'm1', page: 248, heading: '第8章 › 8.2 分块查找', content: '分块查找把表分成若干块，块间按关键字有序、块内可无序；建立索引表记录每块最大关键字与起始地址。查找时先折半或顺序定位块，再在块内顺序查找，平均查找长度介于顺序查找与折半查找之间。', kpIds: ['kp-block'] },
  { id: 'c41', materialId: 'm1', page: 322, heading: '第9章 › 9.6 外部排序', content: '外部排序的数据量大于内存，需分趟进行：先内部排序生成初始归并段，再多路归并。增加归并路数 k 可减少归并趟数 ⌈log_k m⌉，但 k 路选最小值的比较次数增加，败者树可把每次选择降到 O(log k)。', kpIds: ['kp-external'] },
  { id: 'c42', materialId: 'm2', page: 88, heading: '串 › next 数组手算', content: 'next 数组手算方法：next[1]=0；对每个位置 j，找模式串前 j-1 个字符的最长相等前后缀，其长度加 1 即 next[j]。若不存在相等前后缀，则 next[j]=1。考试中也可理解为“失配后把模式串右移到最长前缀与主串后缀对齐”。', kpIds: ['kp-kmp'] },
  { id: 'c43', materialId: 'm2', page: 196, heading: '外部排序 › 败者树', content: '败者树是一棵完全二叉树，内部结点记录比较的“败者”，冠军留在根的上方。k 路归并时，每次只需沿一条根到叶的路径更新，比较次数为 O(log k)，相比每次扫描 k 个归并段显著减少。', kpIds: ['kp-external'] },
  { id: 'c44', materialId: 'm4', page: 12, heading: '图论笔记 › 并查集优化', content: '并查集用数组 parent 表示每个元素的父结点，根结点 parent 指向自身。find 沿父链找根并做路径压缩；union 可把较小秩的树挂到较大秩的树下。两者结合后，n 次操作的均摊时间近似 O(n α(n))，可视为常数。', kpIds: ['kp-forest'] }
]

export const questions: Question[] = [
  { id: 'q1', knowledgeId: 'kp-bigo', type: 'single', stem: '以下代码段的时间复杂度是（ ）。\nfor (i = 1; i <= n; i++)\n  for (j = 1; j <= n; j *= 2)\n    x++;', options: [{ label: 'A', content: 'O(n)' }, { label: 'B', content: 'O(n log n)' }, { label: 'C', content: 'O(n²)' }, { label: 'D', content: 'O(log n)' }], answer: 'B', analysis: '外层循环执行 n 次；内层 j 每次乘 2，执行 ⌊log₂n⌋+1 次。两者相乘得 O(n log n)。', scoringPoints: ['外层循环 n 次', '内层循环 log n 次', '相乘得 n log n'], difficulty: 0.45, bloom: 3, source: 'real' },
  { id: 'q2', knowledgeId: 'kp-bigo', type: 'blank', stem: '若 T(n) = 2n³ + 5n² + 100，则 T(n) = O(______)。', answer: 'n^3', analysis: '只保留最高阶项并忽略系数，因此为 O(n³)。', scoringPoints: ['最高阶项 n³', '忽略系数 2'], difficulty: 0.3, bloom: 2, source: 'ai' },
  { id: 'q3', knowledgeId: 'kp-seqlist', type: 'single', stem: '在长度为 n 的顺序表第 i 个位置插入元素，平均需要移动的元素个数为（ ）。', options: [{ label: 'A', content: 'n' }, { label: 'B', content: 'n/2' }, { label: 'C', content: '(n-1)/2' }, { label: 'D', content: 'n-1' }], answer: 'B', analysis: '插入位置等概率出现，平均移动次数为 n/2；删除的平均移动次数为 (n-1)/2。', scoringPoints: ['插入平均 n/2', '删除平均 (n-1)/2'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q4', knowledgeId: 'kp-linked', type: 'short', stem: '简述单链表就地逆置的三指针算法思想，并给出时间复杂度。', answer: '设 pre 初值为空，cur 指向首元结点。循环中用 next 暂存 cur 的后继，令 cur->next 指向 pre，然后 pre=cur、cur=next。循环结束时 pre 指向新的首元结点。时间复杂度 O(n)，空间复杂度 O(1)。', analysis: '关键在于先用 next 保存后继，避免断链；三个指针同步后移，一趟完成反转。', scoringPoints: ['pre 初值为空', 'cur 指向首元结点', 'next 暂存后继', 'cur->next 指向 pre', '三指针同步后移', '时间复杂度 O(n)', '空间复杂度 O(1)'], difficulty: 0.65, bloom: 4, source: 'real' },
  { id: 'q5', knowledgeId: 'kp-queue', type: 'single', stem: '循环队列长度为 MaxSize，front 指向队头元素，rear 指向队尾元素的下一个位置，并牺牲一个存储单元。队满条件是（ ）。', options: [{ label: 'A', content: 'rear == front' }, { label: 'B', content: '(rear + 1) % MaxSize == front' }, { label: 'C', content: '(front + 1) % MaxSize == rear' }, { label: 'D', content: 'rear - front == MaxSize' }], answer: 'B', analysis: '队空为 front==rear；牺牲一个单元后，队满为 (rear+1)%MaxSize==front。', scoringPoints: ['队空 front==rear', '队满 (rear+1)%MaxSize==front'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q6', knowledgeId: 'kp-stack', type: 'single', stem: '三个不同元素依次入栈，可能得到的出栈序列共有（ ）种。', options: [{ label: 'A', content: '3' }, { label: 'B', content: '4' }, { label: 'C', content: '5' }, { label: 'D', content: '6' }], answer: 'C', analysis: '合法出栈序列数为卡特兰数 C(6,3)/(3+1)=5。', scoringPoints: ['卡特兰数', 'C(2n,n)/(n+1)'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q7', knowledgeId: 'kp-btree-prop', type: 'single', stem: '一棵二叉树中度为 2 的结点有 15 个，则叶子结点的个数为（ ）。', options: [{ label: 'A', content: '14' }, { label: 'B', content: '15' }, { label: 'C', content: '16' }, { label: 'D', content: '17' }], answer: 'C', analysis: '任意非空二叉树满足 n0 = n2 + 1，因此叶子数为 16。', scoringPoints: ['n0=n2+1', '代入 n2=15'], difficulty: 0.4, bloom: 2, source: 'real' },
  { id: 'q8', knowledgeId: 'kp-btree-prop', type: 'blank', stem: '深度为 5 的二叉树至多有 ______ 个结点。', answer: '31', analysis: '深度为 k 的二叉树至多有 2^k - 1 个结点，2^5-1=31。', scoringPoints: ['2^k-1', '31'], difficulty: 0.35, bloom: 2, source: 'ai' },
  { id: 'q9', knowledgeId: 'kp-traverse', type: 'short', stem: '已知二叉树的先序序列为 ABDECF，中序序列为 DBEACF，写出后序序列并说明还原步骤。', answer: '后序序列为 DEBFCA。先序首元素 A 为根；在中序中找到 A，左侧 DBE 为左子树、右侧 CF 为右子树；对左右子树递归执行同样步骤，最后按左右根输出。', analysis: '先序定根、中序分左右，递归还原。', scoringPoints: ['DEBFCA', '先序首元素定根', '中序划分左右子树', '递归还原'], difficulty: 0.7, bloom: 4, source: 'real' },
  { id: 'q10', knowledgeId: 'kp-huffman', type: 'single', stem: '权值为 {2, 3, 5, 7} 的四个叶子构造哈夫曼树，其带权路径长度 WPL 为（ ）。', options: [{ label: 'A', content: '30' }, { label: 'B', content: '32' }, { label: 'C', content: '34' }, { label: 'D', content: '36' }], answer: 'B', analysis: '合并 2+3=5，再合并 5+5=10，最后 7+10=17。WPL=2×3+3×3+5×2+7×1=32。', scoringPoints: ['每次合并最小两棵', 'WPL=Σ权值×深度', '结果 32'], difficulty: 0.6, bloom: 3, source: 'real' },
  { id: 'q11', knowledgeId: 'kp-avl', type: 'single', stem: '在 AVL 树中插入结点后，某结点平衡因子变为 2，且新结点插入在其左孩子的左子树中，应进行的调整是（ ）。', options: [{ label: 'A', content: 'LL 型，右旋一次' }, { label: 'B', content: 'RR 型，左旋一次' }, { label: 'C', content: 'LR 型，先左旋再右旋' }, { label: 'D', content: 'RL 型，先右旋再左旋' }], answer: 'A', analysis: '左孩子的左子树过高为 LL 型，对失衡结点做一次右旋即可恢复平衡。', scoringPoints: ['LL 型', '右旋'], difficulty: 0.55, bloom: 3, source: 'ai' },
  { id: 'q12', knowledgeId: 'kp-graph-store', type: 'single', stem: '对有 n 个顶点、e 条边的无向图，采用邻接表存储时空间复杂度为（ ）。', options: [{ label: 'A', content: 'O(n)' }, { label: 'B', content: 'O(e)' }, { label: 'C', content: 'O(n + e)' }, { label: 'D', content: 'O(n²)' }], answer: 'C', analysis: '邻接表需 n 个顶点表结点与 2e 个边表结点，空间 O(n+e)。', scoringPoints: ['顶点表 n', '边表 2e', 'O(n+e)'], difficulty: 0.4, bloom: 2, source: 'real' },
  { id: 'q13', knowledgeId: 'kp-graph-traverse', type: 'short', stem: 'BFS 为什么能求无权图的单源最短路径？说明其依赖的数据结构与正确性依据。', answer: 'BFS 借助队列，按距源点的层次逐层扩展。无权图中每条边权为 1，首次访问某顶点时所经过的边数最少，因此得到的就是最短路径长度。每个顶点最多入队一次，时间复杂度 O(n+e)。', analysis: '队列保证先进先出，从而保证层次顺序；首次访问即最短是无权图的关键性质。', scoringPoints: ['队列', '逐层扩展', '首次访问即最短', '边权为 1', 'O(n+e)'], difficulty: 0.65, bloom: 4, source: 'real' },
  { id: 'q14', knowledgeId: 'kp-mst', type: 'single', stem: '关于最小生成树的 Prim 与 Kruskal 算法，下列说法正确的是（ ）。', options: [{ label: 'A', content: 'Prim 更适合稀疏图' }, { label: 'B', content: 'Kruskal 使用并查集判断是否成环' }, { label: 'C', content: 'Prim 的时间复杂度为 O(e log e)' }, { label: 'D', content: 'Kruskal 更适合稠密图' }], answer: 'B', analysis: 'Prim 复杂度 O(n²) 适合稠密图；Kruskal 按边排序并用并查集判环，复杂度 O(e log e)，适合稀疏图。', scoringPoints: ['Prim O(n²) 稠密', 'Kruskal O(e log e) 稀疏', '并查集判环'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q15', knowledgeId: 'kp-sp', type: 'single', stem: 'Dijkstra 算法不能正确处理以下哪种情况（ ）。', options: [{ label: 'A', content: '有向图' }, { label: 'B', content: '无向图' }, { label: 'C', content: '含负权边的图' }, { label: 'D', content: '稠密图' }], answer: 'C', analysis: 'Dijkstra 基于贪心，负权边可能使已确定顶点的最短距离继续变小，破坏正确性；含负权边应使用 Bellman-Ford 等算法。', scoringPoints: ['贪心前提', '负权边破坏正确性'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q16', knowledgeId: 'kp-sp', type: 'short', stem: '写出 Dijkstra 算法的核心步骤，并说明为什么它不适用于负权边。', answer: '初始化 dist[源点]=0，其余为 ∞，所有顶点未确定；每轮选择 dist 最小的未确定顶点 u 加入确定集合，并用 u 松弛其所有邻接边；重复 n 轮。负权边可能使已确定顶点的距离再次变小，而算法不再更新已确定顶点，因此贪心选择失效。', analysis: '核心是贪心选点 + 松弛；负权边破坏“已确定顶点距离最优”的不变量。', scoringPoints: ['初始化 dist', '选最小未确定点', '松弛邻接边', '重复 n 轮', '负权破坏贪心正确性'], difficulty: 0.75, bloom: 5, source: 'real' },
  { id: 'q17', knowledgeId: 'kp-topo', type: 'single', stem: '对有向图进行拓扑排序，若输出的顶点数小于图中顶点总数，则说明（ ）。', options: [{ label: 'A', content: '图不连通' }, { label: 'B', content: '图中存在环' }, { label: 'C', content: '图是 DAG' }, { label: 'D', content: '图中有孤立点' }], answer: 'B', analysis: '拓扑排序只能输出入度为 0 的顶点；若剩余顶点入度均不为 0，则它们构成环。', scoringPoints: ['入度为 0', '剩余顶点构成环'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q18', knowledgeId: 'kp-binsearch', type: 'blank', stem: '对长度为 1000 的有序表进行折半查找，最多需要比较 ______ 次。', answer: '10', analysis: '最多比较次数为 ⌊log₂n⌋+1 = 9+1 = 10。', scoringPoints: ['⌊log₂1000⌋+1', '10'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q19', knowledgeId: 'kp-hash', type: 'single', stem: '当散列表的装填因子 α 增大时，通常会发生（ ）。', options: [{ label: 'A', content: '查找效率提高' }, { label: 'B', content: '冲突概率增大' }, { label: 'C', content: '空间利用率降低' }, { label: 'D', content: '散列函数失效' }], answer: 'B', analysis: '装填因子 α = 记录数 / 表长，α 越大表越满，冲突概率越高，平均查找长度增大。', scoringPoints: ['α=n/m', '冲突概率增大'], difficulty: 0.4, bloom: 2, source: 'real' },
  { id: 'q20', knowledgeId: 'kp-quick', type: 'short', stem: '快速排序在什么情况下退化为 O(n²)？给出一种可行的优化方法。', answer: '当序列基本有序且固定选择第一个元素作为枢轴时，每次划分极不均衡，递归深度达到 n，时间复杂度退化为 O(n²)。优化方法：三数取中选枢轴、随机选择枢轴、小规模子序列改用插入排序。', analysis: '快排性能取决于划分均衡程度；固定端点为枢轴在有序输入下最差。', scoringPoints: ['基本有序', '枢轴选择不当', '划分不均衡', '三数取中', '随机枢轴'], difficulty: 0.65, bloom: 4, source: 'real' },
  { id: 'q21', knowledgeId: 'kp-select', type: 'single', stem: '堆排序中，建初始堆的时间复杂度是（ ）。', options: [{ label: 'A', content: 'O(n)' }, { label: 'B', content: 'O(n log n)' }, { label: 'C', content: 'O(n²)' }, { label: 'D', content: 'O(log n)' }], answer: 'A', analysis: '自底向上建堆的总比较次数为 O(n)；之后 n 次调整每次 O(log n)，整体 O(n log n)。', scoringPoints: ['自底向上建堆', 'O(n)'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q22', knowledgeId: 'kp-merge', type: 'single', stem: '下列排序算法中，稳定且时间复杂度为 O(n log n) 的是（ ）。', options: [{ label: 'A', content: '快速排序' }, { label: 'B', content: '堆排序' }, { label: 'C', content: '归并排序' }, { label: 'D', content: '希尔排序' }], answer: 'C', analysis: '归并排序稳定且时间复杂度 O(n log n)，空间复杂度 O(n)；快排与堆排不稳定，希尔排序不稳定。', scoringPoints: ['归并稳定', 'O(n log n)', '空间 O(n)'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q23', knowledgeId: 'kp-insert', type: 'single', stem: '对基本有序的序列进行排序，下列算法中效率最高的是（ ）。', options: [{ label: 'A', content: '直接插入排序' }, { label: 'B', content: '快速排序' }, { label: 'C', content: '简单选择排序' }, { label: 'D', content: '堆排序' }], answer: 'A', analysis: '基本有序时直接插入排序只需少量移动，时间复杂度接近 O(n)，优于其他三种。', scoringPoints: ['基本有序', '插入排序最好 O(n)'], difficulty: 0.4, bloom: 2, source: 'real' },
  { id: 'q24', knowledgeId: 'kp-expr', type: 'short', stem: '简述中缀表达式转后缀表达式时运算符栈的处理规则。', answer: '遇操作数直接输出；遇运算符时，若栈顶运算符优先级不低于当前运算符则持续弹出并输出，然后当前运算符入栈；遇左括号直接入栈；遇右括号则弹出并输出直到左括号，左括号出栈但不输出。', analysis: '核心是保证高优先级运算符先输出，括号强制改变优先级。', scoringPoints: ['操作数直接输出', '比较优先级', '左括号入栈', '右括号弹出到左括号'], difficulty: 0.6, bloom: 4, source: 'real' },
  { id: 'q25', knowledgeId: 'kp-staticlink', type: 'single', stem: '关于静态链表，下列说法正确的是（ ）。', options: [{ label: 'A', content: '支持随机访问且插入删除均为 O(1)' }, { label: 'B', content: '用数组下标模拟指针，插入删除不需移动元素' }, { label: 'C', content: '必须使用连续空间且按位查找为 O(1)' }, { label: 'D', content: '不能实现链式存储结构' }], answer: 'B', analysis: '静态链表用数组下标代替指针，插入删除只修改 next 下标，不需移动元素；但不支持按下标随机访问，查找仍需沿链遍历。', scoringPoints: ['数组下标模拟指针', '插入删除不改位置', '查找 O(n)'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q26', knowledgeId: 'kp-deque', type: 'single', stem: '双端队列最核心的结构特点是（ ）。', options: [{ label: 'A', content: '只能在队尾插入、队头删除' }, { label: 'B', content: '允许在两端插入和删除' }, { label: 'C', content: '只能后进先出' }, { label: 'D', content: '必须使用循环数组存储' }], answer: 'B', analysis: '双端队列允许队头与队尾两端插入删除；栈和队列都可视为它的特例。存储方式可以是数组或链表。', scoringPoints: ['两端插入删除', '栈队列的特例'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q27', knowledgeId: 'kp-kmp', type: 'single', stem: '与朴素字符串匹配相比，KMP 算法的主要优势是（ ）。', options: [{ label: 'A', content: '利用 next 数组避免主串指针回溯，最坏 O(n+m)' }, { label: 'B', content: '通过哈希跳跃，平均 O(n)' }, { label: 'C', content: '只能处理英文字符串' }, { label: 'D', content: '不需要任何预处理' }], answer: 'A', analysis: 'KMP 预处理模式串得到 next 数组，失配时只移动模式串，主串指针不回溯，最坏时间复杂度 O(n+m)。', scoringPoints: ['next 数组', '主串不回溯', 'O(n+m)'], difficulty: 0.5, bloom: 3, source: 'real' },
  { id: 'q28', knowledgeId: 'kp-kmp', type: 'short', stem: '简述 KMP 中 next 数组的含义，并说明失配时为什么主串指针不需要回溯。', answer: 'next[j] 表示模式串前 j-1 个字符的最长相等前后缀长度（不同教材下标定义略有差异）。失配时，已匹配的主串后缀与模式串前缀存在相等部分，直接把模式串右移到该前缀与主串后缀对齐即可，因此主串指针 i 不需要回退。', analysis: '关键在于利用模式串自身的重复结构，把已经匹配过的信息保留下来。', scoringPoints: ['最长相等前后缀', '模式串右移对齐', '主串指针不回溯', '最坏 O(n+m)'], difficulty: 0.65, bloom: 4, source: 'real' },
  { id: 'q29', knowledgeId: 'kp-matrix', type: 'single', stem: '将 n 阶对称矩阵的下三角（含对角线）按行优先压缩到一维数组，下标从 1 开始，则 a[i][j]（i≥j）对应的一维下标为（ ）。', options: [{ label: 'A', content: 'i(i-1)/2 + j' }, { label: 'B', content: 'i(i+1)/2 + j' }, { label: 'C', content: 'j(j-1)/2 + i' }, { label: 'D', content: 'i×n + j' }], answer: 'A', analysis: '前 i-1 行共有 1+2+…+(i-1)=i(i-1)/2 个元素，第 i 行第 j 列前还有 j-1 个元素，因此下标为 i(i-1)/2+j。', scoringPoints: ['下三角行优先', '前 i-1 行元素数', '下标映射'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q30', knowledgeId: 'kp-sparse', type: 'single', stem: '稀疏矩阵的三元组表通常存储哪些信息（ ）。', options: [{ label: 'A', content: '行下标、列下标、元素值' }, { label: 'B', content: '仅存储元素值' }, { label: 'C', content: '仅存储行数与列数' }, { label: 'D', content: '邻接点的编号' }], answer: 'A', analysis: '三元组表只存非零元素，每项包含行、列与值；此外还要记录矩阵的行数、列数与非零元素个数。', scoringPoints: ['只存非零元素', '行、列、值', '记录矩阵规模'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q31', knowledgeId: 'kp-thread', type: 'short', stem: '简述线索二叉树的作用，以及它相比普通二叉树遍历的优势。', answer: '线索二叉树利用结点中的空指针存放遍历前驱或后继线索，并用标志位区分孩子指针与线索。这样遍历时不需要递归或辅助栈，可在 O(1) 空间内完成，并能快速找到指定结点的前驱与后继。', analysis: '本质是用空间换时间：把空闲指针利用起来，消除遍历时的栈开销。', scoringPoints: ['空指针存前驱后继', '标志位区分线索', '无需栈', '快速找前驱后继'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q32', knowledgeId: 'kp-forest', type: 'single', stem: '并查集同时使用路径压缩与按秩合并后，单次操作的均摊时间复杂度约为（ ）。', options: [{ label: 'A', content: '近似 O(1)' }, { label: 'B', content: 'O(log n)' }, { label: 'C', content: 'O(n)' }, { label: 'D', content: 'O(n²)' }], answer: 'A', analysis: '两种优化结合后，单次操作的均摊时间为 O(α(n))，其中 α 为反阿克曼函数，增长极慢，可视为常数。', scoringPoints: ['路径压缩', '按秩合并', '均摊近似 O(1)'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q33', knowledgeId: 'kp-forest', type: 'short', stem: '写出树转换为二叉树的口诀，并说明每个结点的左右指针分别指向什么。', answer: '口诀是“左孩子右兄弟”：每个结点的左指针指向它的第一个孩子，右指针指向它在树中的下一个兄弟。转换后二叉树的根为原树的根，且根结点没有右子树。', analysis: '该表示法把多叉的层次关系转成二叉结构，森林中每棵树的根也按兄弟关系相连。', scoringPoints: ['左孩子右兄弟', '左指针指第一个孩子', '右指针指下一个兄弟'], difficulty: 0.5, bloom: 3, source: 'real' },
  { id: 'q34', knowledgeId: 'kp-connect', type: 'single', stem: '具有 n 个顶点的无向图，若要保证一定连通，至少需要（ ）条边。', options: [{ label: 'A', content: 'n-1' }, { label: 'B', content: 'n' }, { label: 'C', content: 'n+1' }, { label: 'D', content: 'n(n-1)/2' }], answer: 'A', analysis: 'n 个顶点的连通图至少有 n-1 条边；恰好 n-1 条且连通时是一棵树，少一条边必然不连通。', scoringPoints: ['连通最少边数 n-1', '树的性质'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q35', knowledgeId: 'kp-critical', type: 'single', stem: '在 AOE 网中，关键路径是（ ）。', options: [{ label: 'A', content: '从源点到汇点的最短路径' }, { label: 'B', content: '从源点到汇点的最长路径' }, { label: 'C', content: '边数最多的路径' }, { label: 'D', content: '任意一条路径' }], answer: 'B', analysis: '关键路径的长度决定整个工程的最短完成时间，因此它是源点到汇点的最长路径；关键活动的最早开始时间等于最迟开始时间。', scoringPoints: ['关键路径最长', '决定工期', 'e=l'], difficulty: 0.55, bloom: 2, source: 'real' },
  { id: 'q36', knowledgeId: 'kp-critical', type: 'blank', stem: '某 AOE 网的关键路径长度为 18，则完成整个工程的最短时间为 ______。', answer: '18', analysis: '关键路径长度就是完成工程的最短时间，任何关键活动延误都会导致工期延长。', scoringPoints: ['关键路径长度=最短工期'], difficulty: 0.4, bloom: 2, source: 'real' },
  { id: 'q37', knowledgeId: 'kp-block', type: 'single', stem: '分块查找要求数据满足（ ）。', options: [{ label: 'A', content: '块间有序、块内有序' }, { label: 'B', content: '块间有序、块内可无序' }, { label: 'C', content: '块间无序、块内有序' }, { label: 'D', content: '块间与块内都可无序' }], answer: 'B', analysis: '分块查找要求块间按关键字有序，块内可以无序；索引表记录每块最大关键字与起始地址，块内用顺序查找。', scoringPoints: ['块间有序', '块内可无序', '索引表'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q38', knowledgeId: 'kp-external', type: 'single', stem: '外部排序最常用的基本方法是（ ）。', options: [{ label: 'A', content: '快速排序' }, { label: 'B', content: '多路归并排序' }, { label: 'C', content: '堆排序' }, { label: 'D', content: '基数排序' }], answer: 'B', analysis: '外部排序先把数据分段读入内存内部排序，生成初始归并段，再多路归并；减少归并趟数是优化的核心。', scoringPoints: ['初始归并段', '多路归并', '减少 I/O'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q39', knowledgeId: 'kp-external', type: 'short', stem: '外部排序中为什么要使用败者树？它解决了什么问题？', answer: '多路归并时需要在 k 个归并段的当前元素中反复选出最小值。若每次线性扫描，比较次数为 O(k)；败者树把比较组织成完全二叉树，每次只需沿一条路径更新，比较次数降为 O(log k)，从而减少归并过程中的比较开销。', analysis: '败者树优化的是k 路选最小值的比较次数，而不是磁盘 I/O 次数。', scoringPoints: ['k 路选最小', '线性扫描 O(k)', '败者树 O(log k)', '减少比较次数'], difficulty: 0.65, bloom: 4, source: 'real' },
  { id: 'q40', knowledgeId: 'kp-seqlist', type: 'single', stem: '在长度为 n 的顺序表中删除一个元素，平均需要移动多少个元素（ ）。', options: [{ label: 'A', content: 'n/2' }, { label: 'B', content: '(n-1)/2' }, { label: 'C', content: 'n' }, { label: 'D', content: '1' }], answer: 'B', analysis: '删除第 i 个元素需移动 n-i 个元素，等概率平均为 (n-1)/2，数量级为 O(n)。', scoringPoints: ['删除移动 n-i', '平均 (n-1)/2', 'O(n)'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q41', knowledgeId: 'kp-linked', type: 'single', stem: '判断单链表中是否存在环，最常用的方法是（ ）。', options: [{ label: 'A', content: '快慢指针' }, { label: 'B', content: '双栈' }, { label: 'C', content: '排序后查找' }, { label: 'D', content: '随机访问' }], answer: 'A', analysis: '快指针每次走两步、慢指针每次走一步；若存在环，两者必在环内相遇；若快指针到达空指针，则无环。', scoringPoints: ['快慢指针', '相遇则有环', 'O(n) 时间 O(1) 空间'], difficulty: 0.5, bloom: 3, source: 'real' },
  { id: 'q42', knowledgeId: 'kp-queue', type: 'short', stem: '写出循环队列的队空、队满与队列长度公式，并说明为什么要牺牲一个存储单元。', answer: '队空：front == rear；队满：(rear + 1) % MaxSize == front；队列长度：(rear - front + MaxSize) % MaxSize。若不让出一个单元，队空与队满都表现为 front == rear，无法区分，因此通常牺牲一个单元作为约定。', analysis: '循环队列的核心是取模与边界约定，牺牲一个单元是最常见的实现方式。', scoringPoints: ['队空条件', '队满条件', '队长公式', '区分空满'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q43', knowledgeId: 'kp-btree-prop', type: 'single', stem: '深度为 h 的完全二叉树最少有多少个结点（ ）。', options: [{ label: 'A', content: '2^(h-1)' }, { label: 'B', content: '2^h - 1' }, { label: 'C', content: '2^h' }, { label: 'D', content: 'h' }], answer: 'A', analysis: '完全二叉树前 h-1 层是满的，共 2^(h-1)-1 个结点；第 h 层至少有 1 个结点，因此最少为 2^(h-1) 个。', scoringPoints: ['前 h-1 层满', '第 h 层至少 1 个', '最少 2^(h-1)'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q44', knowledgeId: 'kp-huffman', type: 'single', stem: '哈夫曼编码属于（ ）。', options: [{ label: 'A', content: '定长编码' }, { label: 'B', content: '前缀编码' }, { label: 'C', content: '后缀编码' }, { label: 'D', content: '循环编码' }], answer: 'B', analysis: '哈夫曼编码中任何编码都不是另一个编码的前缀，因此解码时不会产生歧义，属于前缀编码。', scoringPoints: ['前缀编码', '解码无歧义', 'WPL 最小'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q45', knowledgeId: 'kp-graph-store', type: 'single', stem: '无向图邻接矩阵中，第 i 行非零元素的个数等于（ ）。', options: [{ label: 'A', content: '顶点 i 的度' }, { label: 'B', content: '顶点 i 的入度' }, { label: 'C', content: '图的边数' }, { label: 'D', content: '图的顶点数' }], answer: 'A', analysis: '无向图邻接矩阵对称，第 i 行非零元素表示与顶点 i 相邻的顶点个数，即顶点 i 的度。', scoringPoints: ['无向图邻接矩阵', '行非零数=度'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q46', knowledgeId: 'kp-graph-traverse', type: 'single', stem: '采用邻接表存储图时，DFS 遍历的时间复杂度为（ ）。', options: [{ label: 'A', content: 'O(n)' }, { label: 'B', content: 'O(e)' }, { label: 'C', content: 'O(n+e)' }, { label: 'D', content: 'O(n²)' }], answer: 'C', analysis: '邻接表需访问每个顶点一次、每条边两次（无向图），总代价 O(n+e)；邻接矩阵才是 O(n²)。', scoringPoints: ['邻接表', 'O(n+e)', '与邻接矩阵区分'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q47', knowledgeId: 'kp-mst', type: 'single', stem: '使用邻接矩阵实现 Prim 算法，其时间复杂度为（ ）。', options: [{ label: 'A', content: 'O(n)' }, { label: 'B', content: 'O(n²)' }, { label: 'C', content: 'O(e log e)' }, { label: 'D', content: 'O(n+e)' }], answer: 'B', analysis: '邻接矩阵下 Prim 需要 n 次选最小、每次扫描 n 个顶点，复杂度 O(n²)，适合稠密图；Kruskal 为 O(e log e)。', scoringPoints: ['Prim O(n²)', '适合稠密图'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q48', knowledgeId: 'kp-hash', type: 'single', stem: '采用开放定址法处理冲突的散列表，删除元素时通常应（ ）。', options: [{ label: 'A', content: '直接把该位置置空' }, { label: 'B', content: '做删除标记' }, { label: 'C', content: '立即重新散列整张表' }, { label: 'D', content: '不允许删除' }], answer: 'B', analysis: '直接置空会截断后续冲突元素的探测链，导致查找失败；应使用墓碑标记，查找时继续探测。', scoringPoints: ['开放定址', '删除标记', '避免截断探测链'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q49', knowledgeId: 'kp-btree', type: 'single', stem: 'B+ 树与 B 树的主要区别是（ ）。', options: [{ label: 'A', content: 'B+ 树所有关键字都出现在叶子结点，且叶子结点用链表相连' }, { label: 'B', content: 'B+ 树的非叶结点也存放记录' }, { label: 'C', content: 'B+ 树不支持范围查询' }, { label: 'D', content: 'B+ 树不是平衡树' }], answer: 'A', analysis: 'B+ 树非叶结点只作索引，所有关键字与记录都在叶子层，叶子链表使范围查询与顺序遍历更高效。', scoringPoints: ['关键字全在叶子', '叶子链表', '非叶只作索引'], difficulty: 0.6, bloom: 2, source: 'real' },
  { id: 'q50', knowledgeId: 'kp-select', type: 'single', stem: '大根堆中，任一非叶结点与其孩子结点的关系是（ ）。', options: [{ label: 'A', content: '大于等于孩子结点' }, { label: 'B', content: '小于等于孩子结点' }, { label: 'C', content: '一定等于孩子结点' }, { label: 'D', content: '没有确定关系' }], answer: 'A', analysis: '大根堆满足每个结点都不小于其左右孩子，因此堆顶是最大值；小根堆相反。', scoringPoints: ['大根堆性质', '堆顶最大'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q51', knowledgeId: 'kp-merge', type: 'single', stem: '归并排序的空间复杂度是（ ）。', options: [{ label: 'A', content: 'O(1)' }, { label: 'B', content: 'O(log n)' }, { label: 'C', content: 'O(n)' }, { label: 'D', content: 'O(n²)' }], answer: 'C', analysis: '归并需要与原数组等长的辅助数组存放合并结果，空间复杂度 O(n)；递归栈为 O(log n)，但主导项是 O(n)。', scoringPoints: ['辅助数组 O(n)', '稳定', 'O(n log n)'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q52', knowledgeId: 'kp-insert', type: 'single', stem: '希尔排序的稳定性是（ ）。', options: [{ label: 'A', content: '稳定' }, { label: 'B', content: '不稳定' }, { label: 'C', content: '取决于增量序列' }, { label: 'D', content: '只对整数稳定' }], answer: 'B', analysis: '希尔排序按增量分组进行插入排序，相同关键字可能跨组交换，无法保证相对次序，因此不稳定。', scoringPoints: ['希尔排序不稳定', '分组插入'], difficulty: 0.45, bloom: 2, source: 'real' },
  { id: 'q53', knowledgeId: 'kp-topo', type: 'short', stem: '拓扑排序如何判断一个有向图中是否存在环？', answer: '使用 Kahn 算法反复取出入度为 0 的顶点并删除其出边；若最终输出的顶点数小于图中顶点总数，说明剩余顶点相互依赖，存在环。也可用 DFS 的三色标记或逆后序检测回边。', analysis: '核心是环上的顶点入度永远不会同时降为 0，因此无法全部输出。', scoringPoints: ['Kahn 入度 0', '输出数小于 n 则有环', 'DFS 回边'], difficulty: 0.55, bloom: 3, source: 'real' },
  { id: 'q54', knowledgeId: 'kp-binsearch', type: 'single', stem: '折半查找的判定树是一棵（ ）。', options: [{ label: 'A', content: '完全二叉树' }, { label: 'B', content: '平衡二叉树' }, { label: 'C', content: '普通多叉树' }, { label: 'D', content: '哈夫曼树' }], answer: 'B', analysis: '折半查找每次取中点，左右子区间长度最多相差 1，因此判定树是平衡二叉树（不一定是完全二叉树）。', scoringPoints: ['判定树平衡', '比较次数=树高'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q55', knowledgeId: 'kp-btree-prop', type: 'blank', stem: '一棵完全二叉树共有 1000 个结点，则它的叶子结点数为 ______。', answer: '500', analysis: '完全二叉树中叶子结点数 = n - ⌊n/2⌋ = 1000 - 500 = 500。', scoringPoints: ['完全二叉树叶子数', 'n - ⌊n/2⌋'], difficulty: 0.5, bloom: 3, source: 'real' },
  { id: 'q56', knowledgeId: 'kp-expr', type: 'single', stem: '后缀表达式「3 4 + 5 *」的运算结果是（ ）。', options: [{ label: 'A', content: '35' }, { label: 'B', content: '23' }, { label: 'C', content: '60' }, { label: 'D', content: '12' }], answer: 'A', analysis: '先算 3+4=7，再算 7×5=35。后缀表达式遇到运算符就弹出两个操作数计算并压回栈。', scoringPoints: ['3+4=7', '7×5=35', '栈求值'], difficulty: 0.4, bloom: 2, source: 'real' },
  { id: 'q57', knowledgeId: 'kp-quick', type: 'single', stem: '快速排序的平均时间复杂度是（ ）。', options: [{ label: 'A', content: 'O(n)' }, { label: 'B', content: 'O(n log n)' }, { label: 'C', content: 'O(n²)' }, { label: 'D', content: 'O(log n)' }], answer: 'B', analysis: '平均情况下每次划分较均匀，递归深度 O(log n)，每层代价 O(n)，总复杂度 O(n log n)；最坏 O(n²)。', scoringPoints: ['平均 O(n log n)', '最坏 O(n²)'], difficulty: 0.4, bloom: 1, source: 'real' },
  { id: 'q58', knowledgeId: 'kp-avl', type: 'single', stem: 'AVL 树中任一结点的平衡因子绝对值不超过（ ）。', options: [{ label: 'A', content: '0' }, { label: 'B', content: '1' }, { label: 'C', content: '2' }, { label: 'D', content: '3' }], answer: 'B', analysis: 'AVL 树要求每个结点左右子树高度差绝对值不超过 1，超过时通过 LL/RR/LR/RL 旋转恢复平衡。', scoringPoints: ['平衡因子 ≤1', '四种旋转'], difficulty: 0.45, bloom: 1, source: 'real' },
  { id: 'q59', knowledgeId: 'kp-thread', type: 'single', stem: '在中序线索二叉树中，某结点的右线索通常指向（ ）。', options: [{ label: 'A', content: '右孩子' }, { label: 'B', content: '中序后继' }, { label: 'C', content: '中序前驱' }, { label: 'D', content: '根结点' }], answer: 'B', analysis: '当结点没有右孩子时，右指针改为右线索，指向该结点在中序遍历中的后继；左线索指向前驱。', scoringPoints: ['右线索=中序后继', '左线索=前驱'], difficulty: 0.5, bloom: 2, source: 'real' },
  { id: 'q60', knowledgeId: 'kp-external', type: 'single', stem: '对 m 个初始归并段做 k 路归并，归并趟数约为（ ）。', options: [{ label: 'A', content: '⌈log_k m⌉' }, { label: 'B', content: '⌈log_m k⌉' }, { label: 'C', content: 'k/m' }, { label: 'D', content: 'm/k' }], answer: 'A', analysis: '每趟把 k 个归并段合成一个，归并段数按 k 倍减少，因此趟数为 ⌈log_k m⌉；增大 k 可减少 I/O 趟数。', scoringPoints: ['k 路归并', '趟数 log_k m', '减少 I/O'], difficulty: 0.55, bloom: 3, source: 'real' }
]

const cardSeeds: Array<[string, string, string, number, number, number, number]> = [
  ['kp-queue', '循环队列（牺牲一个单元）的队空、队满条件与队列长度公式？', '队空：front==rear；队满：(rear+1)%MaxSize==front；长度：(rear-front+MaxSize)%MaxSize。', 4.2, 4.6, 3, 0],
  ['kp-btree-prop', '任意非空二叉树中，叶子结点数 n0 与度为 2 的结点数 n2 有何关系？', 'n0 = n2 + 1。可由结点总数与边数两个等式联立推出。', 6.5, 4.2, 4, 0],
  ['kp-huffman', 'n 个叶子的哈夫曼树共有多少个结点？WPL 如何计算？', '共 2n-1 个结点，不存在度为 1 的结点；WPL = Σ(叶子权值 × 叶子深度)。', 5.1, 4.8, 2, 0],
  ['kp-sp', 'Dijkstra 的时间复杂度与适用边界是什么？', '朴素实现 O(n²)，堆优化 O((n+e)log n)；适用于非负权图，不能处理负权边。', 3.4, 5.2, 2, 1],
  ['kp-mst', 'Prim 与 Kruskal 的适用场景和复杂度？', 'Prim O(n²) 适合稠密图；Kruskal O(e log e) 用并查集判环，适合稀疏图。', 7.2, 4.4, 3, 0],
  ['kp-quick', '快速排序在什么情况下退化为 O(n²)？如何优化？', '序列基本有序且固定取首元素为枢轴时最坏；可用三数取中、随机枢轴、小规模插入排序优化。', 2.6, 5.4, 2, 2],
  ['kp-select', '堆排序的建堆复杂度与整体复杂度？', '自底向上建堆 O(n)；整体 O(n log n)，空间 O(1)，不稳定，升序用大根堆。', 9.1, 4.1, 3, 0],
  ['kp-avl', 'AVL 树四种失衡类型分别如何旋转？', 'LL 右旋、RR 左旋、LR 先左旋后右旋、RL 先右旋后左旋。', 1.5, 5.6, 1, 2],
  ['kp-graph-traverse', 'BFS 依赖什么数据结构？为什么能求无权图最短路？', '依赖队列逐层扩展；无权边权为 1，首次访问某顶点时的层数即最短路径长度。', 3.8, 4.3, 2, 1],
  ['kp-topo', '拓扑排序如何判断有向图中是否存在环？', '反复输出入度为 0 的顶点；若最终输出顶点数小于总数，则剩余顶点构成环。', 8.4, 4.7, 2, 0],
  ['kp-binsearch', '折半查找最多比较次数与判定树高度关系？', '最多比较 ⌊log₂n⌋+1 次，等于判定树高度；要求有序且顺序存储。', 5.9, 3.9, 5, 0],
  ['kp-hash', '装填因子 α 的定义及其对查找性能的影响？', 'α = 记录数 / 表长；α 越大冲突概率越高，平均查找长度越大。', 11.2, 4.0, 3, 0],
  ['kp-merge', '哪些排序算法稳定且时间复杂度 O(n log n)？', '归并排序（空间 O(n)）与基数排序（O(d(n+r))）稳定；快排、堆排、希尔不稳定。', 6.8, 4.5, 4, 0],
  ['kp-asym', 'O、Ω、Θ 三种渐进记号分别表示什么？', 'O 为渐近上界，Ω 为渐近下界，Θ 为同阶紧确界。', 4.6, 3.8, 4, 0],
  ['kp-kmp', 'KMP 的 next 数组含义与最坏时间复杂度？', 'next[j] 为模式串前 j-1 个字符的最长相等前后缀长度；失配时模式串右移、主串不回溯，最坏 O(n+m)。', 3.2, 5.1, 2, 1],
  ['kp-critical', '关键路径的求解步骤与 ve / vl 的含义？', '按拓扑序求事件最早发生 ve（前驱最大），按逆拓扑序求最迟发生 vl（后继最小）；e=l 的活动为关键活动。', 2.4, 5.5, 1, 2],
  ['kp-external', '外部排序为什么用多路归并？败者树优化了什么？', '增加归并路数 k 可减少 I/O 趟数 ⌈log_k m⌉；败者树把 k 路选最小值的比较次数从 O(k) 降到 O(log k)。', 4.1, 5.0, 2, 1],
  ['kp-forest', '并查集的两种优化及其复杂度？', 'find 路径压缩 + union 按秩合并，单次操作均摊 O(α(n))，近似常数。', 5.3, 4.4, 3, 0]
]

export function createFlashcards(): Flashcard[] {
  const dueOffsets = [-2.2, -0.4, -1.1, 0.2, -0.8, 0.6, -0.2, 1.4, -0.1, 0.9, -1.6, 2.2, 1.1, -0.6, -1.3, 0.4, -0.7, 1.8]
  return cardSeeds.map(([kid, front, back, stability, difficulty, reps, lapses], i) => ({
    id: `f${i + 1}`,
    knowledgeId: kid,
    front,
    back,
    sourceType: i % 3 === 0 ? 'attempt' : 'material',
    state: reps === 0 ? 0 : 2,
    stability,
    difficulty,
    reps,
    lapses,
    dueAt: hoursFromNow(dueOffsets[i] * 24),
    lastReviewAt: hoursFromNow(-24 * (reps + 2))
  }))
}

export function createPlan(): StudyPlan {
  return {
    id: 'plan-1',
    title: '408 数据结构 · 18 天冲刺计划',
    goal: '专业课从 92 分提升到 120 分，重点补齐图论与排序',
    startDate: dateStr(-12),
    endDate: dateStr(18),
    dailyMinutes: 90,
    progress: 0.64,
    status: 1,
    generatedBy: 'ai'
  }
}

const taskTitles: Array<[string, PlanTask['type'], number, string]> = [
  ['复习到期闪卡', 'review', 15, ''],
  ['精读「最短路径 Dijkstra」P208-212', 'read', 25, 'kp-sp'],
  ['最短路径专项 · 6 道自适应题', 'practice', 30, 'kp-sp'],
  ['重做错题「哈夫曼树 WPL」', 'practice', 12, 'kp-huffman'],
  ['输出：手绘「图论」知识导图', 'output', 15, 'ch-graph'],
  ['复盘今日错因并更新计划', 'output', 10, '']
]

export function createTasks(): PlanTask[] {
  const tasks: PlanTask[] = []
  const offsets = [-2, -1, 0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 3, 4, 4, 5, 5]
  const titlePool: Array<[string, PlanTask['type'], number, string]> = [
    ['复习到期闪卡', 'review', 15, ''],
    ['精读「图的存储」邻接矩阵与邻接表', 'read', 20, 'kp-graph-store'],
    ['图论基础专项 8 题', 'practice', 25, 'kp-graph-store'],
    ['复习「二叉树性质」闪卡', 'review', 12, 'kp-btree-prop'],
    ['精读「最小生成树」Prim / Kruskal', 'read', 25, 'kp-mst'],
    ['最小生成树专项 5 题', 'practice', 25, 'kp-mst'],
    ['输出：排序算法对比一页纸', 'output', 20, 'ch-sort'],
    ['精读「最短路径 Dijkstra」', 'read', 25, 'kp-sp'],
    ['最短路径专项 6 题', 'practice', 30, 'kp-sp'],
    ['重做错题「哈夫曼树 WPL」', 'practice', 12, 'kp-huffman'],
    ['输出：手绘「图论」知识导图', 'output', 15, 'ch-graph'],
    ['精读「快速排序」划分过程', 'read', 20, 'kp-quick'],
    ['排序专项 10 题', 'practice', 35, 'ch-sort'],
    ['复盘本周错因', 'output', 15, ''],
    ['模考：图论 + 排序综合卷', 'practice', 45, 'ch-graph'],
    ['复盘模考并生成周报', 'output', 20, '']
  ]
  let idx = 0
  offsets.forEach((off, dayIdx) => {
    const count = dayIdx === 2 ? 6 : 2
    for (let i = 0; i < count; i++) {
      const src = off === 0 ? taskTitles[i] : titlePool[idx % titlePool.length]
      tasks.push({
        id: `t-${idx + 1}`,
        date: dateStr(off),
        type: src[1],
        title: src[0],
        kpId: src[3] || undefined,
        estMinutes: src[2],
        actualMinutes: off < 0 ? src[2] : off === 0 && i < 2 ? src[2] : 0,
        status: off < 0 ? 1 : off === 0 && i < 2 ? 1 : 0,
        sortNo: i
      })
      idx++
    }
  })
  return tasks
}

export function createDailyStats(): DailyStat[] {
  const minutes = [72, 95, 48, 110, 86, 64, 120, 78, 92, 55, 105, 88, 76, 46]
  const qs = [18, 24, 12, 30, 22, 14, 35, 20, 26, 10, 28, 24, 18, 8]
  const reviews = [10, 15, 8, 20, 12, 9, 22, 14, 18, 7, 20, 16, 12, 5]
  const delta = [0.6, 0.9, 0.4, 1.2, 0.7, 0.5, 1.4, 0.8, 1.0, 0.3, 1.1, 0.9, 0.7, 0.2]
  return minutes.map((m, i) => {
    const correct = Math.round(qs[i] * (0.68 + ((i * 7) % 18) / 100))
    return {
      date: dateStr(i - (minutes.length - 1)),
      studyMinutes: m,
      questionCount: qs[i],
      correctCount: correct,
      reviewCount: reviews[i],
      masteryDelta: delta[i],
      streak: Math.max(1, 12 - (minutes.length - 1 - i))
    }
  })
}

export function createMessages(name: string): ChatMessage[] {
  return [
    {
      id: 'msg-welcome',
      role: 'assistant',
      agent: 'tutor',
      depth: 2,
      createdAt: new Date(Date.now() - 120000).toISOString(),
      model: 'LearnFlow-Local-7B',
      followups: ['用生活类比讲讲 Dijkstra', '为什么负权边会让 Dijkstra 失效？', '给我出一道最短路径的真题'],
      content: `${name}，欢迎回来。\n\n我已经读取了你的 4 份已解析资料（共 760 个切片），并同步了你最近的掌握度状态：\n\n- **最短路径** 掌握度 0.20，是当前最薄弱的考点；\n- **拓扑排序** 0.16，且与最短路径存在前置依赖；\n- 今日有 **5 张闪卡** 到期，建议在精读前先完成复习。\n\n你可以直接向我提问，我会基于你自己的资料作答，并在每段结论后标注可跳转的页码。试试问我：「Dijkstra 为什么不能处理负权边？」`
    }
  ]
}

export const groupMembers: GroupMember[] = [
  { id: 'g1', name: '陈屿', avatar: '屿', streak: 21, todayMinutes: 96, mastery: 0.72, status: '正在刷图论专项' },
  { id: 'g2', name: '林知序', avatar: '知', streak: 12, todayMinutes: 46, mastery: 0.58, isMe: true, status: '正在精读最短路径' },
  { id: 'g3', name: '苏晓', avatar: '晓', streak: 12, todayMinutes: 68, mastery: 0.61, status: '复习闪卡中' },
  { id: 'g4', name: '周野', avatar: '野', streak: 9, todayMinutes: 35, mastery: 0.54, status: '刚刚完成每日任务' },
  { id: 'g5', name: '沈迟', avatar: '迟', streak: 6, todayMinutes: 22, mastery: 0.49, status: '30 分钟前在线' }
]

export const initialUsage: AiUsage = {
  tokensIn: 184620,
  tokensOut: 96420,
  costYuan: 0.28,
  cacheHitRate: 0.42,
  calls: 168
}

export const defaultSettings: AppSettings = {
  engine: 'local',
  apiBase: 'https://ark.cn-beijing.volces.com/api/v3',
  apiKey: '',
  model: 'doubao-pro-32k',
  sound: true
}

export function createAttemptSeed(): Attempt[] {
  return [
    { id: 'a1', questionId: 'q5', knowledgeId: 'kp-queue', userAnswer: 'A', score: 0, isCorrect: false, spendSeconds: 48, comment: '混淆了队空与队满条件。', hitPoints: [], missingPoints: ['队满 (rear+1)%MaxSize==front'], wrongReason: '概念混淆', scene: 'practice', createdAt: new Date(Date.now() - 3 * DAY).toISOString() },
    { id: 'a2', questionId: 'q10', knowledgeId: 'kp-huffman', userAnswer: 'C', score: 0, isCorrect: false, spendSeconds: 92, comment: '合并顺序正确，但 WPL 计算时深度取错。', hitPoints: ['每次合并最小两棵'], missingPoints: ['WPL=Σ权值×深度', '结果 32'], wrongReason: '计算失误', scene: 'practice', createdAt: new Date(Date.now() - 2 * DAY).toISOString() },
    { id: 'a3', questionId: 'q7', knowledgeId: 'kp-btree-prop', userAnswer: 'C', score: 100, isCorrect: true, spendSeconds: 25, comment: '正确，能熟练使用 n0=n2+1。', hitPoints: ['n0=n2+1', '代入 n2=15'], missingPoints: [], wrongReason: '', scene: 'practice', createdAt: new Date(Date.now() - 1 * DAY).toISOString() }
  ]
}

export function createReviewLogs(): ReviewLog[] {
  return [
    { id: 'r1', cardId: 'f2', rating: 3, prevInterval: 4, nextInterval: 7, stability: 6.5, elapsedDays: 4, reviewedAt: new Date(Date.now() - 2 * DAY).toISOString() },
    { id: 'r2', cardId: 'f5', rating: 2, prevInterval: 5, nextInterval: 7, stability: 7.2, elapsedDays: 5, reviewedAt: new Date(Date.now() - 3 * DAY).toISOString() },
    { id: 'r3', cardId: 'f1', rating: 4, prevInterval: 2, nextInterval: 5, stability: 4.2, elapsedDays: 2, reviewedAt: new Date(Date.now() - 1 * DAY).toISOString() }
  ]
}
