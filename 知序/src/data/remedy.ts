import type { KnowledgePoint } from '@/types'

export interface RemedyCheck {
  stem: string
  options: string[]
  answer: number
  explain: string
}

export interface Remedy {
  definition: string
  points: Array<{ title: string; desc: string }>
  check?: RemedyCheck
}

const REMEDIES: Record<string, Remedy> = {
  'kp-queue': {
    definition: '队列是先进先出（FIFO）的线性结构；循环队列用取模把数组首尾相接，并用「牺牲一个单元」区分队空与队满。',
    points: [
      { title: '两个边界条件', desc: '队空：front == rear；队满：(rear + 1) % MaxSize == front。' },
      { title: '队长公式', desc: 'len = (rear − front + MaxSize) % MaxSize，注意 rear 绕回时不能直接相减。' },
      { title: '它在哪里被用到', desc: 'BFS、层序遍历、Kahn 拓扑排序都依赖队列；队列不稳，这些算法都会跟着出错。' }
    ],
    check: {
      stem: '循环队列 MaxSize = 8，front = 3、rear = 6，当前队列长度是多少？',
      options: ['2', '3', '4', '5'],
      answer: 1,
      explain: 'len = (6 − 3 + 8) % 8 = 3。先加 MaxSize 再取模，才能处理 rear 绕回的情况。'
    }
  },
  'kp-seqlist': {
    definition: '顺序表用一段连续空间存储元素，逻辑相邻即物理相邻，因此支持按下标随机访问。',
    points: [
      { title: '随机访问 O(1)', desc: '地址 = 起始地址 + i × 元素大小，一步定位。' },
      { title: '插入删除 O(n)', desc: '平均需要移动约 n/2 个元素；这是顺序存储的固有代价。' },
      { title: '与链表的边界', desc: '频繁按位查找选顺序表，频繁中间插入删除选链表。' }
    ],
    check: {
      stem: '在长度为 n 的顺序表中间插入一个元素，平均需要移动多少个元素？',
      options: ['O(1)', 'O(log n)', 'O(n)', 'O(n²)'],
      answer: 2,
      explain: '平均移动 n/2 个元素，数量级为 O(n)。这正是顺序表与链表最核心的差异。'
    }
  },
  'kp-graph-traverse': {
    definition: '图的遍历从起点出发沿边访问所有可达顶点：DFS 借助栈或递归，BFS 借助队列，并必须用访问标记避免重复。',
    points: [
      { title: 'BFS 与队列', desc: 'BFS 按层扩展，天然适合求无权图最短路；它的待访问集合就是队列。' },
      { title: 'DFS 与栈', desc: 'DFS 一条路走到底，递归调用栈或显式栈保存回退点。' },
      { title: '复杂度', desc: '邻接表 O(V+E)，邻接矩阵 O(V²)；遍历一次每个顶点、每条边。' }
    ],
    check: {
      stem: 'BFS 遍历图时，通常借助哪种结构管理待访问结点？',
      options: ['栈', '队列', '散列表', '并查集'],
      answer: 1,
      explain: 'BFS 需要“先发现先扩展”，因此使用先进先出的队列；DFS 才用栈。'
    }
  },
  'kp-graph-store': {
    definition: '邻接矩阵用 V×V 的二维数组表示边，邻接表为每个顶点挂一条边链表，两者决定后续算法的复杂度。',
    points: [
      { title: '稠密图用矩阵', desc: '边数接近 V² 时矩阵更直观，判断两点是否相邻 O(1)。' },
      { title: '稀疏图用邻接表', desc: '只存实际存在的边，遍历某点邻居的代价与它的度成正比。' },
      { title: '空间差异', desc: '矩阵固定 O(V²)，邻接表 O(V+E)。' }
    ],
    check: {
      stem: '对于边数远小于 V² 的稀疏图，更适合使用哪种存储结构？',
      options: ['邻接矩阵', '邻接表', '完全二叉树', '散列表'],
      answer: 1,
      explain: '邻接表只保存实际存在的边，空间 O(V+E)，遍历邻居也更高效。'
    }
  },
  'kp-stack': {
    definition: '栈是后进先出（LIFO）的受限线性表，只在栈顶插入和删除，是递归与深度优先的底层结构。',
    points: [
      { title: '典型应用', desc: '括号匹配、表达式求值、函数调用栈、DFS 回退。' },
      { title: '出栈序列', desc: 'n 个元素依次入栈，合法出栈序列数为卡特兰数 C(2n,n)/(n+1)。' },
      { title: '与队列的分工', desc: '需要“回退”用栈，需要“按层推进”用队列。' }
    ],
    check: {
      stem: 'n 个元素依次入栈，可能得到的不同出栈序列数量是？',
      options: ['n!', '2ⁿ', '卡特兰数 C(2n,n)/(n+1)', 'n²'],
      answer: 2,
      explain: '合法出栈序列受栈的 LIFO 约束，数量为卡特兰数，而不是全排列 n!。'
    }
  },
  'kp-bigo': {
    definition: '大 O 记号描述算法运行时间的增长上界：只保留最高阶项、忽略常数系数，关注 n 增大时的趋势。',
    points: [
      { title: '定义', desc: '存在正常数 c 和 n₀，当 n ≥ n₀ 时 T(n) ≤ c·f(n)，记作 T(n)=O(f(n))。' },
      { title: '常见阶', desc: 'O(1) < O(log n) < O(n) < O(n log n) < O(n²) < O(2ⁿ)。' },
      { title: '别漏掉空间', desc: '递归算法除变量外，还要把调用栈深度计入空间复杂度。' }
    ],
    check: {
      stem: 'T(n) = 3n² + 5n + 7 的时间复杂度是？',
      options: ['O(n)', 'O(n log n)', 'O(n²)', 'O(n³)'],
      answer: 2,
      explain: '只保留最高阶项 n² 并忽略系数 3，因此是 O(n²)。'
    }
  },
  'kp-binsearch': {
    definition: '折半查找在有序表中每次比较中间元素，把待查区间缩小一半，用判定树可以精确分析比较次数。',
    points: [
      { title: '前提', desc: '表必须有序且支持随机访问，否则无法直接取中点。' },
      { title: '比较次数', desc: '最多 ⌊log₂n⌋ + 1 次，判定树高度为 ⌈log₂(n+1)⌉。' },
      { title: '与 B 树的关系', desc: 'B 树是多路平衡查找树，本质上是折半思想的多叉扩展。' }
    ],
    check: {
      stem: '长度为 n 的有序表做折半查找，最多比较次数约为？',
      options: ['⌊log₂n⌋ + 1', 'n/2', 'n', '√n'],
      answer: 0,
      explain: '每次折半，最多走完判定树的一条根到叶路径，比较次数为 ⌊log₂n⌋ + 1。'
    }
  },
  'kp-btree-prop': {
    definition: '二叉树的基本性质来自结点数与边数的关系，其中 n0 = n2 + 1 是最高频的计算起点。',
    points: [
      { title: '核心性质', desc: '叶结点数 n0 = 度为 2 的结点数 n2 + 1。' },
      { title: '层次上界', desc: '第 i 层最多 2^(i−1) 个结点，高度 h 的二叉树最多 2^h − 1 个结点。' },
      { title: '完全二叉树', desc: '按层编号后，结点 i 的左右孩子为 2i 与 2i+1。' }
    ],
    check: {
      stem: '任意非空二叉树中，叶结点数 n0 与度为 2 的结点数 n2 的关系是？',
      options: ['n0 = n2', 'n0 = n2 + 1', 'n0 = 2n2', 'n0 = n2 − 1'],
      answer: 1,
      explain: '由边数关系可推出 n0 = n2 + 1，这是二叉树性质计算题的起点。'
    }
  },
  'kp-linked': {
    definition: '单链表用指针把离散结点串起来，插入删除只需修改指针，但按下标查找必须从头遍历。',
    points: [
      { title: '查找 O(n)', desc: '没有随机访问能力，找第 i 个结点要从头走 i 步。' },
      { title: '已知前驱插入 O(1)', desc: '修改两根指针即可完成，但找前驱本身可能是 O(n)。' },
      { title: '防断链', desc: '先让新结点指向后继，再让前驱指向新结点，顺序不能反。' }
    ],
    check: {
      stem: '已知单链表中某结点的前驱指针，在该结点后插入一个新结点的时间复杂度是？',
      options: ['O(1)', 'O(log n)', 'O(n)', 'O(n²)'],
      answer: 0,
      explain: '前驱已知时只需修改两根指针，插入本身是 O(1)；难点在于找到前驱。'
    }
  },
  'kp-traverse': {
    definition: '二叉树遍历按访问根的时机分为先序、中序、后序；先序定根、中序分左右，二者结合可唯一还原二叉树。',
    points: [
      { title: '三种顺序', desc: '先序：根左右；中序：左根右；后序：左右根。' },
      { title: '还原套路', desc: '先序第一个元素是根，在中序中切出左右子树，再递归。' },
      { title: '易错点', desc: '先序 + 后序不能唯一还原二叉树，必须要有中序。' }
    ],
    check: {
      stem: '已知一棵二叉树的先序序列和中序序列，能否唯一确定这棵二叉树？',
      options: ['能唯一确定', '不能确定', '只能确定根', '只能确定叶子'],
      answer: 0,
      explain: '先序定根、中序分左右，递归即可唯一还原；只有先序+后序时才无法确定。'
    }
  },
  'kp-quick': {
    definition: '快速排序选一个枢轴进行划分，使左边不大于它、右边不小于它，再递归处理两侧。',
    points: [
      { title: '一趟只保证枢轴到位', desc: '左右子序列内部仍可能无序，这是最常见的误解。' },
      { title: '复杂度', desc: '平均 O(n log n)，最坏 O(n²)；枢轴选择决定性能。' },
      { title: '稳定性', desc: '快速排序不稳定，相等元素的相对次序可能改变。' }
    ],
    check: {
      stem: '快速排序一趟划分结束后，枢轴元素的位置有什么特点？',
      options: ['已到达最终位置', '仍在序列首位', '一定在正中间', '顺序完全不变'],
      answer: 0,
      explain: '划分保证枢轴左边都不大于它、右边都不小于它，因此它已经在最终位置上。'
    }
  },
  'kp-select': {
    definition: '选择排序每趟从未排序区选出最小元素放到前面；堆排序用堆结构反复取出堆顶。',
    points: [
      { title: '建堆 O(n)', desc: '自底向上调整建堆是线性时间，不要误记为 O(n log n)。' },
      { title: '整体 O(n log n)', desc: '每次取堆顶后调整 O(log n)，共 n 次。' },
      { title: '空间与稳定性', desc: '原地 O(1) 空间，但堆排序不稳定。' }
    ],
    check: {
      stem: '堆排序建初始堆的时间复杂度是？',
      options: ['O(n)', 'O(n log n)', 'O(n²)', 'O(log n)'],
      answer: 0,
      explain: '自底向上建堆的总调整代价是线性的，因此建堆为 O(n)，整体排序才是 O(n log n)。'
    }
  },
  'kp-mst': {
    definition: '最小生成树在连通带权无向图中选出 V−1 条边，使所有顶点连通且总权值最小。',
    points: [
      { title: 'Prim', desc: '从一点出发不断加入离当前树最近的顶点，适合稠密图。' },
      { title: 'Kruskal', desc: '按边权从小到大选边，用并查集判断是否成环，适合稀疏图。' },
      { title: '前提', desc: '两者都针对无向连通图；有向图对应的是最小树形图。' }
    ],
    check: {
      stem: 'Kruskal 算法通常借助哪种数据结构判断加入一条边后是否成环？',
      options: ['栈', '队列', '并查集', '散列表'],
      answer: 2,
      explain: '并查集能快速判断两个端点是否已连通，从而避免成环。'
    }
  },
  'kp-topo': {
    definition: '拓扑排序把有向无环图排成线性序列，使每条边都从前面的顶点指向后面的顶点。',
    points: [
      { title: 'Kahn 算法', desc: '反复取出入度为 0 的顶点，借助栈或队列保存候选。' },
      { title: '有环判断', desc: '若最终输出的顶点数少于 V，说明图中存在环。' },
      { title: '关键路径', desc: 'AOE 网在拓扑序基础上计算最早/最迟开始时间。' }
    ],
    check: {
      stem: 'Kahn 算法实现拓扑排序时，通常借助什么结构保存入度为 0 的顶点？',
      options: ['栈或队列', '并查集', '散列表', '邻接矩阵'],
      answer: 0,
      explain: '入度为 0 的顶点进入候选集合，用栈或队列都可以，取出后再更新邻居入度。'
    }
  },
  'kp-kmp': {
    definition: 'KMP 通过 next 数组记录模式串的最长相等前后缀，失配时只移动模式串，主串指针不回溯。',
    points: [
      { title: 'next 数组', desc: 'next[j] 表示模式串前 j-1 个字符的最长相等前后缀长度，失配时令 j = next[j]。' },
      { title: '为什么快', desc: '已经匹配的主串后缀被保留下来，不需要回退主串指针，最坏 O(n+m)。' },
      { title: '易错点', desc: 'next 的下标定义各教材不同，答题时要先写清 next[1] 的值与递推口径。' }
    ],
    check: {
      stem: 'KMP 算法的最坏时间复杂度是？',
      options: ['O(n×m)', 'O(n+m)', 'O(n²)', 'O(m²)'],
      answer: 1,
      explain: '预处理模式串 O(m)，匹配过程主串指针不回溯，共 O(n+m)。'
    }
  },
  'kp-critical': {
    definition: 'AOE 网中关键路径是源点到汇点的最长路径，其长度等于完成整个工程的最短时间。',
    points: [
      { title: 've 与 vl', desc: '事件最早发生时间 ve 按拓扑序取前驱最大；最迟发生时间 vl 按逆拓扑序取后继最小。' },
      { title: '关键活动', desc: '活动的最早开始 e 与最迟开始 l 相等时，该活动是关键活动。' },
      { title: '工期', desc: '关键路径长度就是最短工期；任一关键活动延误都会推迟整个工程。' }
    ],
    check: {
      stem: '某 AOE 网关键路径长度为 18，完成整个工程的最短时间是？',
      options: ['18', '大于 18', '小于 18', '无法确定'],
      answer: 0,
      explain: '关键路径长度即最短工期，等于 18。'
    }
  },
  'kp-external': {
    definition: '外部排序先用内部排序生成初始归并段，再多路归并；败者树用于降低 k 路选最小值的比较次数。',
    points: [
      { title: '减少 I/O', desc: '增大归并路数 k，归并趟数 ⌈log_k m⌉ 减少，磁盘读写次数随之下降。' },
      { title: '败者树', desc: '把 k 路选最小值的比较从 O(k) 降到 O(log k)，树中记录“败者”。' },
      { title: '初始归并段', desc: '置换选择可生成长度大于内存的归并段，进一步减少归并趟数。' }
    ],
    check: {
      stem: '增加 k 路归并的路数 k，主要减少的是？',
      options: ['比较次数', '归并趟数与 I/O 次数', '内存占用', '排序稳定性'],
      answer: 1,
      explain: '趟数为 ⌈log_k m⌉，k 越大趟数越少，I/O 次数随之减少；但单趟比较开销会上升。'
    }
  },
  'kp-forest': {
    definition: '树转二叉树采用“左孩子右兄弟”；并查集用双亲表示法，配合路径压缩与按秩合并。',
    points: [
      { title: '左孩子右兄弟', desc: '左指针指向第一个孩子，右指针指向下一个兄弟；转换后根结点没有右子树。' },
      { title: '路径压缩', desc: 'find 时把路径上的结点直接挂到根下，降低后续查找深度。' },
      { title: '按秩合并', desc: '把较矮的树挂到较高的树下，两种优化结合后单次操作近似 O(1)。' }
    ],
    check: {
      stem: '树转换为二叉树后，根结点的特点是？',
      options: ['有右子树', '没有右子树', '没有左子树', '一定有两个右孩子'],
      answer: 1,
      explain: '根没有兄弟，因此转换后的二叉树根结点没有右子树。'
    }
  },
  'kp-merge': {
    definition: '归并排序把两个有序序列合并为一个有序序列，稳定，但需要与原数组等长的辅助空间。',
    points: [
      { title: '合并 O(n)', desc: '双指针依次比较两个有序段，每次取较小者，合并一趟线性时间。' },
      { title: '整体 O(n log n)', desc: '递归深度 log n，每层合并总代价 O(n)。' },
      { title: '稳定性', desc: '相等时优先取左段元素，因此归并排序稳定；空间 O(n)。' }
    ],
    check: {
      stem: '归并排序的空间复杂度是？',
      options: ['O(1)', 'O(log n)', 'O(n)', 'O(n²)'],
      answer: 2,
      explain: '合并需要等长辅助数组，空间 O(n)；递归栈 O(log n) 不是主导项。'
    }
  },
  'kp-block': {
    definition: '分块查找把表分块，块间有序、块内可无序；先查索引表定位块，再在块内顺序查找。',
    points: [
      { title: '索引表', desc: '记录每块的最大关键字与起始地址，索引表本身有序。' },
      { title: '块长选择', desc: '块长取 √n 时平均查找长度较小，整体性能介于顺序查找与折半查找之间。' },
      { title: '与折半的区别', desc: '折半要求整体有序；分块只要求块间有序，插入删除更灵活。' }
    ],
    check: {
      stem: '分块查找对数据的要求是？',
      options: ['块间有序、块内有序', '块间有序、块内可无序', '块间与块内都无序', '必须整体折半有序'],
      answer: 1,
      explain: '块间必须有序才能建索引；块内可以无序，进块后顺序查找。'
    }
  }
}

export function getRemedy(kp: KnowledgePoint): Remedy {
  const found = REMEDIES[kp.id]
  if (found) return found
  return {
    definition: kp.summary,
    points: [
      { title: '先确认定义', desc: `用自己的话复述「${kp.name}」解决什么问题、前提条件是什么。` },
      { title: '回到原题', desc: '找出原题中哪一步依赖这个前置概念，只重做那一步。' },
      { title: '做一次最小验证', desc: '用一个小例子手算一遍，确认概念与边界条件都对得上。' }
    ]
  }
}
