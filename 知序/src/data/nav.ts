import {
  LayoutDashboard, LibraryBig, Network, MessagesSquare, ListChecks, Layers,
  CalendarRange, LineChart, Users, Camera, FlaskConical, Route, Beaker, PanelsTopLeft
} from 'lucide-vue-next'

export interface NavItem {
  path: string
  label: string
  desc: string
  icon: any
}

export const navGroups: Array<{ label: string; items: NavItem[] }> = [
  {
    label: '学习闭环',
    items: [
      { path: '/dashboard', label: '学习驾驶舱', desc: '今日状态与调度建议', icon: LayoutDashboard },
      { path: '/materials', label: '资料中枢', desc: '上传、解析、切片与检索', icon: LibraryBig },
      { path: '/graph', label: '知识图谱', desc: '知识点关系与掌握度热力', icon: Network },
      { path: '/tutor', label: 'AI 私教', desc: '带引用溯源的苏格拉底式讲解', icon: MessagesSquare },
      { path: '/photo', label: '拍照讲题', desc: '拍照识别题目，只给下一步提示', icon: Camera },
      { path: '/quiz', label: '智能测评', desc: '自适应命题、批改与错因归因', icon: ListChecks },
      { path: '/memory', label: '记忆引擎', desc: 'FSRS 闪卡与每日复习队列', icon: Layers },
      { path: '/plan', label: '学习规划', desc: '目标反推与动态重排', icon: CalendarRange }
    ]
  },
  {
    label: '仿真实验',
    items: [
      { path: '/capture', label: '实验采集', desc: '选项目，上传板书与课堂录音', icon: Beaker },
      { path: '/workbench', label: '实验工作台', desc: '溯源排错、对比实验和导出报告', icon: PanelsTopLeft },
      { path: '/lab', label: '408 实验室', desc: 'Cache、缺页、TCP 与 PV 可视化实验', icon: FlaskConical },
      { path: '/journey', label: '地址的旅程', desc: '跨四门课的交互式地址访问长图', icon: Route }
    ]
  },
  {
    label: '成长与协作',
    items: [
      { path: '/review', label: '输出与复盘', desc: '思维导图、一页纸与周报', icon: LineChart },
      { path: '/group', label: '协作激励', desc: '学习小组、连续天数与 AI 同桌', icon: Users }
    ]
  }
]

export const flatNav = navGroups.flatMap(g => g.items)
