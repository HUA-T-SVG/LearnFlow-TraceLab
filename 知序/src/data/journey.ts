export type CourseTag = '计组' | 'OS' | '数据结构' | '网络'

export interface JourneyFormula {
  name: string
  expr: string
  note: string
}

export interface JourneyExam {
  source: string
  question: string
  answer: string
}

export interface JourneyStage {
  id: string
  index: number
  title: string
  subtitle: string
  icon: string
  accent: string
  courses: CourseTag[]
  latency: string
  summary: string
  detail: string
  formulas: JourneyFormula[]
  exam: JourneyExam
  pitfalls: string[]
  links: string[]
}

export const journeyStages: JourneyStage[] = [
  {
    id: 'va',
    index: 1,
    title: 'CPU 发出虚拟地址',
    subtitle: '一切从一条指令里的地址开始',
    icon: 'cpu',
    accent: '#22d3ee',
    courses: ['计组', 'OS'],
    latency: '0 ns',
    summary: 'CPU 执行 load/store 时发出的是虚拟地址，它由虚拟页号和页内偏移拼成。',
    detail: '以 32 位地址、4KB 页为例：低 12 位是页内偏移，高 20 位是虚拟页号 VPN。CPU 不知道数据最终在哪个物理页，它只负责把 VA 交给 MMU。地址的高位与低位在进入存储层次之前，就已经决定了后面每一步怎么拆。',
    formulas: [
      { name: '地址拆分', expr: 'VA = VPN × 2^offsetBits + offset', note: 'offsetBits = log₂(pageSize)' },
      { name: '4KB 页示例', expr: 'offset = 12 位　VPN = 20 位', note: '32 位虚拟地址下' }
    ],
    exam: {
      source: '408 计组 · 存储系统选择题（真题原型）',
      question: '32 位虚拟地址、页大小 4KB，虚拟页号占多少位？',
      answer: '20 位。低 12 位是页内偏移，剩余 20 位为 VPN。'
    },
    pitfalls: [
      '页内偏移由页大小决定，Cache 块内偏移由块大小决定，两者不要混用。',
      '虚拟地址与物理地址的位数可以不同，页表负责两者之间的映射。',
      '按字节编址时，地址加 1 表示下一个字节，不是下一个字。'
    ],
    links: ['计组 · 地址空间与存储层次', 'OS · 进程虚拟地址空间']
  },
  {
    id: 'tlb',
    index: 2,
    title: 'TLB 查询',
    subtitle: '页表项的专用高速缓存',
    icon: 'search',
    accent: '#2dd4bf',
    courses: ['计组', 'OS'],
    latency: '≈ 1 ns',
    summary: 'TLB 按 VPN 并行查找页表项；命中就直接拿到物理页号，未命中才去查页表。',
    detail: 'TLB 通常采用全相联或组相联，表项包含 VPN tag、PFN、valid、ASID 与权限位。命中时不需要再访问页表；未命中会触发 page walk。TLB 命中与 Cache 命中是两个独立事件：前者解决“地址在哪”，后者解决“数据在哪”。',
    formulas: [
      { name: '命中路径', expr: 'PA = PFN × pageSize + offset', note: 'TLB 命中后直接拼出物理地址' },
      { name: '有效访问时间', expr: 'EAT = h × (t_TLB + t_mem) + (1−h) × (t_TLB + t_walk + t_mem)', note: 'h 为 TLB 命中率' }
    ],
    exam: {
      source: '408 计组 · TLB 与 Cache 联合访问（真题原型）',
      question: 'TLB 命中时，是否还需要访问页表？',
      answer: '不需要。TLB 中已缓存该 VPN 对应的页表项，可直接得到 PFN；只有 TLB 未命中才查页表。'
    },
    pitfalls: [
      'TLB 未命中 ≠ 缺页：页表可能在内存里，只是 TLB 没有缓存。',
      'TLB 命中 ≠ Cache 命中：前者完成地址转换，后者取数据。',
      '进程切换时可能需要刷新 TLB，或用 ASID 区分不同进程。'
    ],
    links: ['计组 · TLB 与 MMU', 'OS · 页表缓存']
  },
  {
    id: 'pagetable',
    index: 3,
    title: '多级页表 walk',
    subtitle: '从 VPN 到 PFN 的树状索引',
    icon: 'table',
    accent: '#8b5cf6',
    courses: ['OS', '数据结构'],
    latency: '1–4 次访存',
    summary: '页表把 VPN 映射为 PFN；多级页表用树状结构，只为真正使用的地址区域分配下级页表。',
    detail: '32 位、4KB 页、4B 页表项时，单级页表需要 2²⁰ × 4B = 4MB。改成两级后：页目录 2¹⁰ 项 × 4B = 4KB，每个二级页表 4KB，按需分配。页表基址存放在 PTBR/CR3，进程切换时一起切换。',
    formulas: [
      { name: '单级页表大小', expr: '2^VPN × PTE_size', note: '32 位 / 4KB 页 / 4B PTE → 4MB' },
      { name: '两级拆分', expr: 'VPN = 页目录号 + 页表索引', note: '各 10 位，页目录 4KB' }
    ],
    exam: {
      source: '408 OS · 二级页表与地址结构（真题原型）',
      question: '为什么多级页表能够节省内存？',
      answer: '不需要为整个虚拟地址空间分配连续页表，只为实际使用的区域分配二级页表；未使用的页目录项保持为空。'
    },
    pitfalls: [
      '多级页表增加了访存次数，TLB 正是为弥补它而存在。',
      '页表项不只存 PFN，还包含 valid、dirty 与保护位。',
      '页表本身也存放在内存中，同样占用物理页。'
    ],
    links: ['OS · 分页存储管理', '数据结构 · 多叉树 / 基数树']
  },
  {
    id: 'check',
    index: 4,
    title: '权限与缺页检查',
    subtitle: '硬件在 PTE 上做最后确认',
    icon: 'shield',
    accent: '#fb7185',
    courses: ['OS', '计组'],
    latency: '≈ 0 ns / trap',
    summary: '硬件检查页表项的有效位与保护位；不通过就触发异常，把控制权交给内核。',
    detail: '有效位为 0 → 缺页异常：页面可能尚未调入物理内存。保护位冲突 → 保护异常/段错误。缺页属于内中断（异常），发生在指令执行过程中；处理完成后要重新执行当前指令，而不是直接执行下一条。',
    formulas: [
      { name: '缺页条件', expr: 'PTE.valid = 0', note: '页不在物理内存' },
      { name: '保护检查', expr: '访问类型 ∩ PTE 权限 = ∅ → 异常', note: '读 / 写 / 执行权限' }
    ],
    exam: {
      source: '408 OS · 缺页异常与中断分类（真题原型）',
      question: '缺页中断属于内中断还是外中断？',
      answer: '内中断（异常）。它由当前指令的执行引起，处理完成后重新执行该指令。'
    },
    pitfalls: [
      '缺页不一定是错误，按需调页时缺页是正常现象。',
      '缺页异常不是外部 I/O 中断，不来自外设。',
      '保护异常与缺页异常的处理路径不同，不要混答。'
    ],
    links: ['OS · 中断与异常', '计组 · 异常控制流']
  },
  {
    id: 'cache',
    index: 5,
    title: 'Cache 查询',
    subtitle: '物理地址进入存储层次',
    icon: 'zap',
    accent: '#22d3ee',
    courses: ['计组'],
    latency: 'L1 ≈ 1 ns',
    summary: '拿到物理地址后，按 Tag / Index / Offset 查 Cache；命中直接返回，未命中才访问主存。',
    detail: '以 32 位物理地址、64B 块、32KB 8 路组相联为例：块内偏移 6 位，组数 64 → 组索引 6 位，Tag 20 位。Cache 行包含 valid、dirty、tag 与数据。TLB 与 Cache 可以并行查找（VIPT），但虚拟索引可能带来别名问题。',
    formulas: [
      { name: '平均访问时间', expr: 'AMAT = t_hit + missRate × missPenalty', note: '多级 Cache 逐级累加' },
      { name: '地址划分', expr: 'PA = Tag | Index | Offset', note: '32KB 8 路 / 64B → 20 | 6 | 6' }
    ],
    exam: {
      source: '408 计组 · Cache 地址划分与 AMAT（真题原型）',
      question: '32 位物理地址、64B 块、32KB 8 路组相联，Tag 占多少位？',
      answer: '组数 = 32KB / (64B × 8) = 64，Index 6 位，Offset 6 位，Tag = 32 − 6 − 6 = 20 位。'
    },
    pitfalls: [
      '虚拟地址索引与物理地址索引可能产生别名（VIPT）。',
      '写回法需要 dirty 位，写直达法不需要。',
      'TLB 命中与 Cache 命中是独立事件，不能互相替代。'
    ],
    links: ['计组 · Cache 与存储层次', 'OS · 物理地址空间']
  },
  {
    id: 'memory',
    index: 6,
    title: '主存访问',
    subtitle: 'Cache 缺失后的下一层',
    icon: 'memory',
    accent: '#fbbf24',
    courses: ['计组', 'OS'],
    latency: '≈ 100 ns',
    summary: 'Cache 缺失时向主存请求一个块；DRAM 行缓冲、突发传输与带宽共同决定缺失代价。',
    detail: '内存控制器把物理地址解析为 bank / row / column。命中行缓冲可以显著降低延迟；一次突发传输只发送一次首地址，随后连续传送多个数据。多级 Cache、预取与写缓冲都会改变实际观察到的延迟。',
    formulas: [
      { name: '缺失代价', expr: 'missPenalty ≈ t_mem + blockSize / bandwidth', note: '块越大，传输项越大' },
      { name: '内存带宽', expr: 'BW = 频率 × 位宽 / 8', note: '单位 B/s' }
    ],
    exam: {
      source: '408 计组 · 主存扩展与带宽（真题原型）',
      question: '地址线与数据线如何决定存储芯片容量？',
      answer: '容量 = 2^地址线数 × 数据线位数；芯片扩展时注意地址线共用与片选信号。'
    },
    pitfalls: [
      '按字节编址与按字编址的容量计算不同。',
      'DRAM 需要周期性刷新，SRAM 不需要。',
      '突发传输只传一次首地址，后续数据连续传输。'
    ],
    links: ['计组 · 主存储器', 'OS · 物理内存管理']
  },
  {
    id: 'fault',
    index: 7,
    title: '缺页中断处理',
    subtitle: '内核接管，把页从磁盘搬进来',
    icon: 'alert',
    accent: '#fb7185',
    courses: ['OS', '计组'],
    latency: '≈ 100 µs – 10 ms',
    summary: '页不在内存 → 缺页异常 → 内核选页框、必要时回写、从磁盘调入、更新页表，再重新执行指令。',
    detail: '处理步骤：保存现场 → 确认缺页原因 → 找空闲页框或按 LRU/Clock 选择牺牲页 → 脏页回写 → 从磁盘读入 → 更新 PTE 与 TLB → 返回用户态重新执行。缺页代价比一次内存访问高几个数量级，这也是“命中率”如此重要的原因。',
    formulas: [
      { name: '有效访问时间', expr: 'EAT = (1−p) × t_mem + p × t_fault', note: 'p 为缺页率' },
      { name: '数量级示例', expr: 'p=10⁻⁴，t_mem=100ns，t_fault=10ms → EAT≈1.1µs', note: '一次缺页抵上千次访存' }
    ],
    exam: {
      source: '408 OS · 页面置换与缺页处理（真题原型）',
      question: 'FIFO 一定比 LRU 差吗？什么是 Belady 异常？',
      answer: '不一定。FIFO 在增加页框时缺页次数可能反而上升，称为 Belady 异常；LRU 不会出现该异常。'
    },
    pitfalls: [
      '缺页处理后重新执行当前指令，不是下一条。',
      '置换算法比较的是缺页次数，不是命中率本身。',
      'LRU 需要记录访问顺序，Clock 是低开销的近似实现。'
    ],
    links: ['OS · 虚拟内存与页面置换', '数据结构 · 栈 / 队列 / 哈希链表实现 LRU']
  },
  {
    id: 'dma',
    index: 8,
    title: 'DMA 回写磁盘',
    subtitle: '把 CPU 从逐字节搬运中解放出来',
    icon: 'drive',
    accent: '#8b5cf6',
    courses: ['计组', 'OS', '网络'],
    latency: '≈ 4 µs 起',
    summary: '脏页回写由 DMA 控制器搬运；CPU 只负责初始化和收尾，完成后通过中断通知。',
    detail: 'CPU 填写源地址、目标地址与传输长度，启动 DMA；DMA 通过总线仲裁占用总线，按块搬运数据，结束后发出中断。与程序查询、中断驱动 I/O 相比，DMA 把 CPU 从逐字节搬运中解放出来，但初始化与完成中断仍需要 CPU。',
    formulas: [
      { name: 'DMA 传输时间', expr: 'T ≈ size / BW + setup', note: '4KB @ 1GB/s ≈ 4µs' },
      { name: 'CPU 占用', expr: '程序查询 > 中断驱动 > DMA', note: 'DMA 只在初始化和完成时打断 CPU' }
    ],
    exam: {
      source: '408 计组 · DMA 与 I/O 方式对比（真题原型）',
      question: 'DMA 方式是否需要 CPU 参与？',
      answer: '需要，但只在初始化（设置寄存器）和结束时（中断处理）参与，数据搬运由 DMA 控制器完成。'
    },
    pitfalls: [
      'DMA 不是“完全不需要 CPU”。',
      'DMA 与 Cache 可能产生一致性问题。',
      '只有脏页才需要回写，干净页可以直接丢弃。'
    ],
    links: ['计组 · DMA 与总线', 'OS · I/O 管理与设备驱动', '网络 · 网卡 DMA']
  },
  {
    id: 'return',
    index: 9,
    title: '返回用户态，指令重执行',
    subtitle: '这一次，地址终于走通全程',
    icon: 'rotate',
    accent: '#2dd4bf',
    courses: ['OS', '计组'],
    latency: 'context switch',
    summary: '页表与 TLB 更新后，CPU 重新执行触发缺页的那条指令；地址旅程完成。',
    detail: '缺页处理返回后，PC 仍指向触发异常的指令。TLB 可能需要 shootdown 或更新；如果页框被换出，还要考虑 Cache 一致性。整个旅程的延迟取决于每一步是否命中：命中路径在纳秒级，缺页路径在微秒到毫秒级。',
    formulas: [
      { name: '命中路径', expr: 'T_hit ≈ t_TLB + t_cache', note: '纳秒级' },
      { name: '缺页路径', expr: 'T_fault ≈ t_TLB + t_walk + t_fault + t_DMA', note: '微秒到毫秒级' }
    ],
    exam: {
      source: '408 OS · 中断返回与指令重执行（真题原型）',
      question: '缺页处理完成后，CPU 从哪里继续执行？',
      answer: '重新执行触发缺页的那条指令；保存的 PC 指向当前指令，而不是下一条。'
    },
    pitfalls: [
      '不要把缺页返回当成普通函数返回。',
      '进程切换与中断返回的现场恢复范围不同。',
      'TLB 未同步会导致地址转换错误。'
    ],
    links: ['OS · 进程上下文与调度', '计组 · 异常与中断返回']
  }
]

export const networkBranch: JourneyStage = {
  id: 'network',
  index: 10,
  title: '支线：同一套 DMA，如何服务网络收包',
  subtitle: '从网卡到协议栈，再到你的浏览器',
  icon: 'globe',
  accent: '#fbbf24',
  courses: ['网络', '计组', 'OS'],
  latency: 'µs – ms',
  summary: '网卡收到帧后，用 DMA 写入内核 ring buffer，再通过中断/NAPI 交给协议栈逐层解封装。',
  detail: 'DMA 描述符环指向内核缓冲区；网卡按描述符写数据并更新状态；CPU 处理中断后，链路层 → 网络层 → 传输层 → 应用层逐层剥离首部。零拷贝、TSO、RSS 等技术都在这一路径上做优化。',
  formulas: [
    { name: '收包延迟', expr: 'T ≈ t_DMA + t_中断 + t_协议栈', note: '中断合并会增大延迟、提升吞吐' },
    { name: '逐层封装', expr: '应用数据 → TCP 段 → IP 包 → 以太网帧', note: '接收端反向解封装' }
  ],
  exam: {
    source: '408 网络 · 协议栈分层与封装（真题原型）',
    question: '数据从应用层到链路层，首部是如何添加的？',
    answer: '逐层封装：TCP 加传输层首部，IP 加网络层首部，以太网加帧头与帧尾；接收端逐层解封装。'
  },
  pitfalls: [
    'DMA 写入的是内核 ring buffer，不是用户缓冲区。',
    '协议栈分层是逻辑分层，不代表每层都复制一次数据。',
    '中断合并 / NAPI 会权衡延迟与吞吐。'
  ],
  links: ['网络 · 协议栈与封装', '计组 · DMA', 'OS · 内核缓冲区']
}

export const latencyLadder = [
  { name: 'TLB 命中', ns: 1, color: '#2dd4bf' },
  { name: 'L1 命中', ns: 1, color: '#22d3ee' },
  { name: 'L2 命中', ns: 10, color: '#38bdf8' },
  { name: 'L3 命中', ns: 30, color: '#8b5cf6' },
  { name: '主存访问', ns: 100, color: '#a78bfa' },
  { name: 'SSD 缺页', ns: 100000, color: '#fbbf24' },
  { name: '磁盘缺页', ns: 10000000, color: '#fb7185' }
]

export const courseMatrix = [
  { course: '计算机组成原理', color: '#22d3ee', role: '地址转换硬件、TLB / Cache、主存、DMA 与总线', points: '地址划分 · AMAT · DMA 方式 · 存储扩展' },
  { course: '操作系统', color: '#8b5cf6', role: '页表管理、缺页异常、页面置换、I/O 与中断', points: '多级页表 · EAT · Belady · 指令重执行' },
  { course: '数据结构', color: '#2dd4bf', role: '多级页表是多叉树，LRU 是哈希链表，Clock 是环形队列', points: '树 · 队列 · 哈希的应用' },
  { course: '计算机网络', color: '#fbbf24', role: '网卡 DMA、ring buffer、协议栈分层与封装', points: '封装 / 解封装 · 收包路径' }
]
