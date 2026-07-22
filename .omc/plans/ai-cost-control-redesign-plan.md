# AI Cost Control — 系统性改造方案 v2（Claude Code 执行手册）

> **项目路径**: `E:\developer\AI-Cost-Control-Expert\frontend`
> **技术栈**: React 19 + TypeScript + Vite 8 + Tailwind CSS 4 + Framer Motion + Recharts + Zustand + TanStack Query
> **目标视觉**: 深色专业 Dashboard（参考 Socials Analytics 风格）
> **参考图特征**: 深色背景 + 圆角卡片容器 + 图标侧边栏Dock + 精致数据可视化
# 必须严格仔细阅读每一行规范要求；必须严格按照该方案进行执行，不要私自瞎搞
---

## 设计规范（基于参考图逆向）

### 色彩系统 — 深色主题为主

```
┌── 背景层级 ─────────────────────────────────────┐
│ --bg-base:        #1C1C1E  (页面主背景)          │
│ --bg-surface:     #2C2C2E  (卡片/容器背景)       │
│ --bg-surface-2:   #3A3A3C  (悬浮层/下拉)         │
│ --bg-elevated:    #48484A  (最高层级/模态)       │
└──────────────────────────────────────────────────┘

┌── 文字 ──────────────────────────────────────────┐
│ --text-primary:   #FFFFFF  (主文字/数字)         │
│ --text-secondary: #EBEBF5  (次要文字, 80%白)      │
│ --text-tertiary:  #8E8E93  (辅助/标签文字)       │
│ --text-quaternary:#545458  (禁用/占位符)         │
└──────────────────────────────────────────────────┘

┌── 边框与分隔 ────────────────────────────────────┐
│ --border-subtle:  rgba(255,255,255,0.08)  卡片边框│
│ --border-strong:  rgba(255,255,255,0.15)  强调边框│
│ --divider:         rgba(255,255,255,0.06)  分隔线 │
└──────────────────────────────────────────────────┘

┌── 语义色 ────────────────────────────────────────┐
│ --accent-blue:    #0A84FF  (主操作/链接/选中)    │
│ --accent-green:   #30D158  (成功/正向趋势)       │
│ --accent-red:     #FF453A  (错误/危险/负向趋势)   │
│ --accent-orange:  #FF9F0A  (警告)                │
│ --accent-purple:  #BF5AF2  (AI/智能)             │
│ --accent-cyan:    #64D2FF  (信息)                │
│ --accent-pink:    #FF375F  (特殊标记)            │
└──────────────────────────────────────────────────┘
```

### 圆角规范

| 元素 | 圆角值 |
|------|--------|
| 页面主容器 | 24px (大圆角，像参考图的外框) |
| 卡片 | 16px |
| 按钮 / Input / Select | 10px |
| Badge / Tag | 6px |
| Avatar | 50% (圆形) |
| 侧边栏 Dock | 20px (胶囊形) |

### 间距规范（8px 基础网格）

| Token | 值 | 用途 |
|-------|-----|------|
| space-1 | 4px | 紧凑元素内间距 |
| space-2 | 8px | 图标与文字间距 |
| space-3 | 12px | 小组件 padding |
| space-4 | 16px | 标准卡片内边距 |
| space-5 | 20px | 大卡片内边距 |
| space-6 | 24px | 区块间距 |
| space-8 | 32px | 页面 section 间距 |

### 字体规范

```
Display (页面标题):  24px / 700 / SF Pro Display / -0.02em tracking
Title  (区块标题):   17px / 600 / SF Pro Display / -0.01em
Body   (正文):       14px / 400 / SF Pro Text    / 0
Caption (标签/说明):  12px / 400 / SF Pro Text    / 0
Tiny   (Badge/表头): 11px / 500 / SF Pro Text    / 0.02em
Number (KPI数值):    28-34px / 700 / tabular-nums
```

---

## 一、致命 Bug 修复（P0 — 必须最先执行）

### Bug-1：`Objects are not valid as a React child` 崩溃

**影响页面**：AI Agent、分析洞察、高级分析、组织管理（至少 4 个页面白屏）

**根因**：某处将 React 组件对象（含 `$$typeof` / `render` key）直接作为子元素渲染。

**Claude Code 修复指令**：

```bash
# 在以下文件中搜索所有可能的错误模式：

重点检查文件清单：
1. src/pages/agent.tsx
   → GlassTabs 的 tabs[].content 属性是否接收了非 JSX 内容
   → 所有 {变量} 直接渲染处，确认变量不是 object 类型

2. src/pages/organizations.tsx
   → 同上，GlassTabs / GlassCard 的 children

3. src/pages/analytics.tsx
   → GlassTabs content 中的图表组件渲染方式

4. src/pages/analysis.tsx
   → 同上

5. 全局搜索模式：在所有 .tsx 文件中查找
   - 将 API 返回的复杂对象直接放在 {} 中渲染的位置
   - 特别是 GlassTabs/GlassCard/GlassModal 的 content/children prop

修复策略：
- 如果变量可能是 object：渲染前加 JSON.stringify() 或确保只取 string/number 字段
- 对所有可能为 null/undefined 的值加空值合并(??)
- 在 ErrorBoundary fallback 中增加开发模式详细错误堆栈输出
```

### Bug-2：`Rendered more hooks than during the previous render` 崩溃

**影响页面**：仪表盘、会话列表等多个页面

**根因**：Hooks 调用顺序不一致——在条件语句、早期 return 之后、或 map 中调用了 Hooks。

**Claude Code 修复指令**：

```bash
严格遵循 Rules of Hooks 逐文件审查：

审查优先级（按截图崩溃频率排序）：
1. src/pages/dashboard.tsx → KpiCard 内部 useRipple() 是否始终调用
2. src/pages/sessions/index.tsx → 是否有条件性 hook
3. src/pages/analysis.tsx → 大量 useQuery 是否都在顶层
4. src/pages/analytics.tsx → 同上
5. src/pages/agent.tsx → 所有 hook 调用位置
6. src/components/layout/sidebar.tsx → useTheme() 等 hook 位置

修复规则：
- 所有 useState/useMemo/useCallback/useQuery 必须在组件顶层调用
- 不能在 if/else/三元/早期return 之后调用 hooks
- 条件性数据获取用 enabled 参数，不用条件性调用
- 运行 npx eslint --fix 启用 react-hooks/rules-of-hooks
```

---

## 二、全局布局架构重构（P0 — 与参考图对齐）

### 2.1 整体布局结构

参考图的布局层次：

```
┌──────────────────────────────────────────────────────────┐
│  浏览器/窗口级外框 (圆角24px, 深色背景 #1C1C1E)          │
│                                                           │
│  ┌────┬─────────────────────────────────────────────┐     │
│  │    │  Top Navigation Bar                         │     │
│  │ S  │  [Logo] [Pages▾] [🔍 Search] [+New] [☀][🔔][👤]│     │
│  │ i  ├─────────────────────────────────────────────┤     │
│  │ d  │                                             │     │
│  │ e  │   Main Content Area                         │     │
│  │ b  │   ┌─────────┬──────────┬──────────┐        │     │
│  │ a  │   │ KPI Card│ KPI Card │ KPI Card │        │     │
│  │ r  │   └─────────┴──────────┴──────────┘        │     │
│  │    │   ┌────────────────────┬───────────┐       │     │
│  │ D  │   │                    │  Side Card│       │     │
│  │ o  │   │   Main Chart       │  (用户/   │       │     │
│  │ c  │   │                    │   统计)   │       │     │
│  │ k  │   └────────────────────┴───────────┘       │     │
│  │    │   ┌──────────┬─────────┬──────────┐       │     │
│  │    │   │ Col 1    │ Col 2   │ Col 3    │       │     │
│  │    │   └──────────┴─────────┴──────────┘       │     │
│  │    │                                             │     │
│  └────┴─────────────────────────────────────────────┘     │
└──────────────────────────────────────────────────────────┘
```

### 2.2 左侧导航 Dock（图标式侧边栏）

**参考图特征**：
- 垂直胶囊形容器（width: 56px, border-radius: 20px）
- 仅显示图标，无文字标签
- 图标垂直排列，间距均匀
- 当前选中项有微妙的亮色背景/边框指示
- 可选：某些图标带 badge 数字角标

**实现方案**：

```tsx
// 新建 src/components/layout/dock-sidebar.tsx

// Dock 导航项定义（仅图标）
const dockItems = [
  { icon: LayoutDashboard, to: '/', label: '仪表盘' },
  { icon: MessageSquare, to: '/sessions', label: '会话' },
  { icon: FolderKanban, to: '/projects', label: '项目' },
  { icon: Wallet, to: '/budgets', label: '预算' },
  { icon: BarChart3, to: '/analysis', label: '分析' },
  { icon: TrendingUp, to: '/analytics', label: '高级分析' },
  { icon: Gauge, to: '/optimization', label: '优化' },
  { icon: Bell, to: '/alerts', label: '告警', badge: alertsCount },
  { icon: Activity, to: '/monitoring', label: '监控' },
  { icon: Bot, to: '/agent', label: 'AI Agent' },
  { icon: MessageCircle, to: '/chat', label: '问答' },
  { icon: Route, to: '/routing', label: '路由' },
  { icon: SearchCheck, to: '/root-cause', label: '根因' },
  // 分隔线
  { icon: Settings, to: '/settings', label: '设置' },
  { icon: Building2, to: '/organizations', label: '组织' },
];

// 视觉规格：
// - 容器: w-14 (56px), rounded-[20px], bg-[--bg-surface], border border-[--border-subtle]
// - 图标按钮: w-10 h-10 mx-auto my-1 rounded-xl flex items-center justify-center
// - 默认: text-[--text-tertiary] hover:bg-white/5 hover:text-[--text-secondary]
// - 选中: bg-[--accent-blue]/15 text-[--accent-blue]
// - Badge: 绝对定位右上角, min-w-4 h-4 rounded-full bg-red text-[10px] font-bold
```

### 2.3 顶部导航栏

**参考图特征**：
- 左侧：Logo/产品名 + Pages 下拉（可选，多工作区时使用）
- 中间：搜索框（圆角输入框）
- 右侧：操作按钮组（+ New Page 主按钮 + 主题切换 + 通知 + 用户头像）

**实现方案**：

```tsx
// 新建 src/components/layout/top-bar.tsx

// 结构（从左到右）：
// [AI Cost Control Logo] ... flex spacer ... [🔍 Search input] [+ 新建 ▼] [☀️ Theme] [🔔 Bell(3)] [Avatar]

// 规格细节：
// - 高度: h-14 (56px)
// - 背景: transparent（融入主内容区）
// - 搜索框: w-64 h-9 rounded-lg bg-[--bg-surface-2] border border-[--border-subtle]
//            placeholder "搜索..."
// - 主按钮: bg-[--accent-blue] text-white rounded-lg px-4 h-9 text-sm font-medium
//            hover:bg-[#0070E0]
// - 通知铃铛: 相对定位, badge 绝对定位右上角
// - 头像: w-8 h-8 rounded-full overflow-hidden
```

---

## 三、原子组件库重写（P1 — 参考图风格）

### 3.1 Card 容器

```
文件: src/components/ui/card.tsx (重写)

视觉规格:
- 背景: var(--bg-surface)
- 边框: 1px solid var(--border-subtle)
- 圆角: 16px
- 内边距: 20px (p-5)
- 阴影: none (纯扁平, 参考图无阴影)
- hover: border-color 变为 var(--border-strong) (微妙提亮)

变体:
- default: 标准 card
- interactive: cursor-pointer, hover 时 bg 提亮到 --bg-surface-2
- compact: p-4 (16px 内边距)
- flush: p-0 (无内边距, 用于表格容器)
```

### 3.2 KPI Stat Card（参考图的核心组件）

```
文件: src/components/ui/kpi-stat-card.tsx (新建)

参考图中 Facebook/Instagram/Twitter 卡片的精确还原:

布局:
┌────────────────────────────────┐
│  🔵 Facebook         ↗ trend  │
│  263,650                       │
│  Followers  +90.2K likes/day   │
└────────────────────────────────┘

规格:
- 背景: var(--bg-surface), 圆角 16px, 边框 subtle
- 图标: 40x40px 圆角方形, 左上角
  - 图标底色: accent-color * 15% opacity
  - 图标颜色: accent-color 本身
- 主数字: 28-32px, bold, tabular-nums, white
- 标签: 13px, tertiary 色
- 趋势箭头: 右上角或数字下方, 绿色↑/红色↓, 12px
- 可选底部辅助信息行
```

### 3.3 Button 系统

```
文件: src/components/ui/button.tsx (重写)

变体:
1. Primary (主操作):
   - bg: var(--accent-blue), text: white
   - hover: brightness(1.15)
   - active: brightness(0.95)
   - 圆角: 10px, 高度: 36px(sm)/44px(default)

2. Secondary (次操作):
   - bg: var(--bg-surface-2), text: var(--text-secondary)
   - border: 1px solid var(--border-subtle)
   - hover: bg 变亮, border 变强

3. Ghost (幽灵):
   - bg: transparent
   - hover: bg-white/5

4. Danger (危险):
   - bg: var(--accent-red), text: white

5. Icon Only (纯图标):
   - w-9 h-9 rounded-lg, 居中图标
```

### 3.4 Input / Select / Search

```
统一风格:
- 背景: var(--bg-surface-2)
- 边框: 1px solid var(--border-subtle)
- 圆角: 10px
- 高度: 36px (compact) / 44px (default)
- 文字: var(--text-primary), 14px
- Placeholder: var(--text-tertiary)
- Focus: border-color var(--accent-blue) + box-shadow 0 0 0 3px rgba(10,132,255,0.15)

Select 下拉面板:
- 背景: var(--bg-elevated)
- 边框: 1px solid var(--border-strong)
- 圆角: 12px
- 阴影: 0 8px 32px rgba(0,0,0,0.4)
- Option hover: bg-white/8
```

### 3.5 Table（数据表格）

```
文件: src/components/ui/table.tsx (重写)

参考图 Recent Posts 风格:

视觉:
- 表头: 11px, uppercase, --text-tertiary, font-medium, letter-spacing 0.04em
- 行高: 44px (h-11)
- 分隔线: 1px solid var(--divider) (极细)
- 斑马纹: 无 (纯色行, hover 时整行高亮 bg-white/4)
- 单元格内边距: 12px 16px
- 数字列: right-aligned, tabular-nums
- 状态badge: 圆角 4px, padding 2px 8px, font-size 11px
```

### 3.6 Segmented Control（Tab 切换器）

```
文件: src/components/ui/segmented-control.tsx (新建)

iOS/macOS 风格分段控件:
- 容器: bg-[--bg-surface-2], rounded-lg, p-1, inline-flex
- 选项: px-4 py-1.5 rounded-md, text-sm
- 选中: bg-[--bg-elevated], text-white, shadow-sm
- 未选中: text-[--text-tertiary], hover:text-[--text-secondary]
- 滑动指示器动画: Framer Motion layoutId
```

### 3.7 Chart 容器规范

```
所有图表必须包裹在 Card 中:

图表内部:
- padding: 16px (图表绘制区)
- Tooltip: 
  背景: var(--bg-elevated), 圆角 8px
  阴影: 0 4px 16px rgba(0,0,0,0.3)
  文字: 12px, padding 6px 10px
- 坐标轴:
  线条: var(--divider)
  文字: var(--text-tertiary), 11px
- 图例:
  形式: 彩色圆点(8px) + 文字标签
  排列: 横向 flex, gap-4, 12px字体

Recharts 配置要点:
- barSize: 柱宽 (bar charts)
- radius: [4, 4, 0, 0] (圆角柱顶)
- stroke: none (面积图/柱状图无边框)
- 渐变填充: 使用 <defs><linearGradient>
- 深色主题下 grid stroke: rgba(255,255,255,0.06)
```

---

## 四、各页面详细改造方案

### 4.1 仪表盘 (`pages/dashboard.tsx`) — 最重要页面

**对标参考图的 Daily Visitors 区域**

```
┌─────────────────────────────────────────────────────────┐
│  仪表盘                                                 │
│                                                         │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │ 💰 总费用  │ │ 💬 会话数  │ │ # Token数 │ │ ⚡ 平均效率│  │
│  │ ¥0.5392  │ │   35     │ │  35.7万  │ │ 662754   │  │
│  │ dashboard │ │          │ │          │ │          │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘  │
│                                                         │
│  ┌────────────────────────────┬──────────────────┐     │
│  │  费用趋势                   │  模型分布         │     │
│  │  [Area Chart]              │  [Donut Chart]   │     │
│  │  日期选择: < 11-20 Jan >   │                  │     │
│  │                            │  deepseek-v4-pro │     │
│  │  ↓ 26.7%  费用             │  deepseek-v4-flash│     │
│  │                            │  deepseek-v4-p...│     │
│  └────────────────────────────┴──────────────────┘     │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  预算概览                                        │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐        │   │
│  │  │ Global   │ │ Backend  │ │ 520      │        │   │
│  │  │ Budget   │ │ API      │ │ data-... │        │   │
│  │  │ ████░░░░ │ │ ░░░░░░░░ │ │ █░░░░░░░ │        │   │
│  │  └──────────┘ └──────────┘ └──────────┘        │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐   │
│  │ ⚠ 异常检测    │ │ 📊 成本归因   │ │ 💡 优化建议   │   │
│  │ 暂无异常...   │ │ deepseek..   │ │ 前往优化...  │   │
│  └──────────────┘ └──────────────┘ └──────────────┘   │
└─────────────────────────────────────────────────────────┘
```

**具体改造要点**：

1. **KPI 行**：4 列等宽网格(grid-cols-4)，每个 KPIStatCard
2. **费用趋势图**：左侧 8 列宽度，面积图(AreaChart)，渐变填充(蓝→透明)，Y轴格式化为¥
3. **模型分布**：右侧 4 列宽度，Donut Chart，中心显示模型总数
4. **预算概览**：3 个横向预算卡，每个含名称+进度条(4px高)+已用/总额
5. **底部三栏**：异常/归因/建议 各一个紧凑卡片

### 4.2 会话列表 (`pages/sessions/index.tsx`)

```
布局:
┌────────────────────────────────────────────────────┐
│  会话列表                    [common.totalItems]    │
│                                                      │
│  [全部 ▾] [模型 ▾] [📅 ~ 📅] [每页 20 ▾]  [⊞ 列] │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │ 项目  │ 模型  │ 开始日期  │ 时长  │ INPUT... │   │
│  │───────│──────│──────────│──────│──────────│   │
│  │ front │ deep │ 06-01    │22.4m │ 12,814   │   │
│  │ front │ deep │ 06-01    │11.7m │  3,587   │   │
│  │ ...   │ ...  │ ...      │ ...  │ ...      │   │
│  └──────────────────────────────────────────────┘   │
│                                                      │
│           共 35 条记录   [< 1/2 >]                   │
└────────────────────────────────────────────────────┘
```

**改造要点**：
- 筛选栏：一行横排，Select 组件统一样式
- 表格：固定表头，Session ID 截断显示，状态用彩色 badge
- 分页：居中，简洁样式

### 4.3 项目管理 (`pages/projects/index.tsx`)

```
布局: 3 列卡片网格 (grid-cols-3)

每张卡片:
┌────────────────────────────────────┐
│  📁  backend-api          ✏️ 🗑️   │
│      /home/backend-api             │
│                                      │
│  📋 会话数  11.00    💰 总费用      │
│              💸 已节省  ¥0.0000     │
└────────────────────────────────────┘
```

### 4.4 分析洞察 (`pages/analysis.tsx`)

```
顶部: 标题 + 天数选择器(30天 ▾) + ▶ 运行分析按钮

Segmented Control Tab 切换:
[优化建议] [节省分析] [费用趋势] [异常检测]

优化建议区:
- 虚拟滚动列表(每页10条)
- 每条: 左色条(红/橙/黄/蓝/灰) + severity badge + 标题 + 描述 + 金额
- 金额右对齐, tabular-nums

路由分析区:
- 左: Donut Chart (模型路由统计)
- 右: Table (路由日志)
- 底部(可折叠): 复杂度评分测试器
```

### 4.5 高级分析 (`pages/analytics.tsx`)

```
顶部: 标题 + 30天选择器

Segmented Control:
[成本归因] [环比对比] [费用预测] [异常检测]

每个 tab:
- 筛选器紧凑横排(一行搞定)
- 图表区域(占主要空间)
- 辅助数据表格(如有)
```

### 4.6 优化规则 (`pages/optimization.tsx`)

```
顶部: 3 个统计卡片横排 (总规则 / 已启用 / 自定义)

规则表格:
- 固定表头
- 类型=彩色badge, 严重度=彩色badge
- 建议文本截断2行
- 操作图标 hover 显示

底部模板区: 4 个横向卡片
  [Expensive Session Detector] [Idle Session Detector]
  [Low Efficiency Session] [High Output Token Session]

最下方: 水平柱状图(节省潜力按类型)
```

### 4.7 AI Agent (`pages/agent.tsx`) — 崩溃页面，先修 Bug

```
修复 Bug 后布局:
- 顶部: 5个KPI横排 (状态/总执行/完成/待处理/总节省)
- 中部左右分栏 (col-span-8 + col-span-4):
  左: 计划列表(Table)
  右: 执行历史(Table)
- 底部(可收起面板): 复杂度评估器
```

### 4.8 其他页面速查

| 页面 | 布局 | 关键组件 |
|------|------|---------|
| **预算管理** | 顶部说明 + 3列预算卡(带Toggle开关) | Toggle, ProgressBar |
| **告警中心** | 筛选dropdown + 数据表格 | Badge(red/orange/yellow) |
| **监控面板** | 2×2服务状态卡片 + 系统健康总览 | StatusIndicator |
| **智能问答** | 左对话历史(280px) + 右聊天区 | MessageBubble |
| **模型路由** | KPI行 + 横向柱状图 + 路由日志表 | HorizontalBarChart |
| **根因分析** | 左表单 + 右结果 | Form, ResultCard |
| **系统设置** | 左段导航 + 右编辑区 | NavList, ConfigEditor |
| **组织管理** | 先修Bug; 左org列表 + 右详情 | OrgTable, MemberList |
| **登录页** | 居中卡片: Logo + 输入 + 按钮 | CenteredCard |

---

## 五、动画规范（克制、精致）

### 允许使用的动画

| 场景 | 效果 | 时长 | 缓动 |
|------|------|------|------|
| 页面入场 | opacity 0→1 + y 8→0 | 300ms | ease-out |
| Card hover | border-color 提亮 | 150ms | ease |
| Button hover | brightness 1.15 | 100ms | ease |
| Button press | scale 0.97 | 80ms | ease |
| Tab 切换 | 指示器 slide(layoutId) | 250ms | spring(1, 100) |
| 数字变化 | opacity crossfade | 300ms | ease |
| 列表项 stagger | 依次 delay(i*40ms) | 400ms total | ease-out |
| Modal 出现 | scale 0.95→1 + opacity | 200ms | ease-out |
| Dock 图标 hover | scale 1.1 + 微发光 | 150ms | ease |

### 禁止使用的效果

- ❌ Liquid glass / sheen 扫光（当前项目的 glass-sheen 类）
- ❌ Ripple 点击扩散
- ❌ backdrop-filter blur > 12px
- ❌ 弹跳/弹性动画（spring damping < 10）
- ❌ 彩色渐变边框
- ❌ 过度的 Framer Motion layout 动画（引起 hooks 错误的元凶之一）

---

## 六、暗色模式 Recharts 图表配色

```
深色图表专用色板（在白色/浅灰背景上清晰可见）:

折线/面积图:
- 主数据线: #0A84FF (蓝)
- 次数据线: #5AC8FA (浅蓝)
- 第三数据线: #BF5AF2 (紫)
- 第四数据线: #FF375F (粉)
- 填充渐变: 线色 → transparent

柱状图:
- 使用上述颜色的 85% 不透明度版本
- 圆角顶部: radius={[4,4,0,0]}

饼图/Donut:
- #0A84FF, #5AC8FA, #BF5AF2, #FF9F0A, #30D158, #FF453A, #FF375F, #64D2FF

坐标轴:
- 网格线: rgba(255,255,255,0.06)
- 轴线: rgba(255,255,255,0.1)
- 文字: #8E8E93 (11px)

Tooltip:
- 背景: #3A3A3C
- 边框: rgba(255,255,255,0.1)
- 文字: #FFFFFF
```

---

## 七、执行顺序（Claude Code 时间线）

### Phase 1：Bug 资清（2-3h）⚠️ 最优先

```
Step 1: 修复 React child error (Bug-1)
  - 重点: agent.tsx, organizations.tsx, analytics.tsx, analysis.tsx
  - 手段: grep 所有 {} 渲染处 + GlassTabs content prop
  - 验证: 每个页面能加载不白屏

Step 2: 修复 Hooks order error (Bug-2)
  - 手段: eslint rules-of-hooks + 人工审查每个文件的 hook 位置
  - 重点: dashboard.tsx, sessions/, analysis.tsx, analytics.tsx
  - 验证: 零 console warning
```

### Phase 2：设计基础设施（3-4h）

```
Step 3: 重写 CSS Design Tokens
  - _colors.css (深色主题完整色板)
  - _themes/_dark.css (默认深色, light 作为可选切换)
  - _elevation.css (无阴影体系, 纯靠亮度层级区分)
  - _spacing.css (8px grid)
  - 更新 index.css 的 @import 顺序

Step 4: 重写 Tier-1 原子组件 (6个核心)
  - card.tsx → 深色扁平卡片
  - button.tsx → 5 种变体
  - input.tsx + select.tsx → 统一深色输入框
  - table.tsx → 深色数据表格
  - segmented-control.tsx → iOS 风格分段控件 (新建)
  - kpi-stat-card.tsx → 参考 Facebook/Instagram 卡片 (新建)

Step 5: 重写 Layout 组件
  - dock-sidebar.tsx → 图标式 Dock 侧边栏 (新建, 替代 sidebar.tsx)
  - top-bar.tsx → 顶部导航栏 (新建)
  - app-layout.tsx → 新布局容器 (重写)
```

### Phase 3：页面逐一改造（8-12h）

```
执行顺序(按用户使用频率降序):
Step 6:  Dashboard     (第一印象, 最高优先)
Step 7:  Sessions List (高频使用)
Step 8:  Projects      (管理入口)
Step 9:  Budgets
Step 10: Analysis      (核心价值页面)
Step 11: Analytics     (高级功能)
Step 12: Optimization
Step 13: Alerts + Monitoring
Step 14: Agent         (先确保Bug修复)
Step 15: Chat
Step 16: Routing + RootCause
Step 17: Settings + Organizations + Login
```

### Phase 4：打磨验证（2-3h）

```
Step 18: 全局动画统一 + 微交互
Step 19: 响应式适配 (≥1200px / ≥768px / <768px 三档)
Step 20: 浅色模式(可选, 作为 theme toggle 选项)
Step 21: 性能审计 (Lighthouse, bundle analysis)
Step 22: E2E 回归 (Playwright 已配置)
```

---

## 八、验收 Checklist

### 功能验收
- [ ] 17 个页面全部正常加载，零白屏零崩溃
- [ ] Console zero React errors/warnings
- [ ] Dock 侧边栏导航正确，当前页高亮准确
- [ ] 所有筛选/搜索/分页/排序功能正常
- [ ] WebSocket 实时更新正常 (Dashboard / Agent)
- [ ] 国际化(i18n)文案不丢失

### 视觉验收（逐条对照参考图）
- [ ] 深色背景 #1C1C1E，卡片 #2C2C2E
- [ ] 卡片圆角 16px，边框 rgba(255,255,255,0.08)
- [ ] 无任何 glass/ripple/sheen 残留效果
- [ ] Dock 侧边栏 56px 宽，胶囊形，纯图标
- [ ] KPI 卡片对标参考图 Facebook/Instagram 卡片风格
- [ ] 图表配色在深色背景下清晰可读
- [ ] 表格斑马纹/分隔线/hover 符合规范
- [ ] Segmented Control 为 iOS 风格
- [ ] 所有圆角/间距/字号走 token 系统

### 性能验收
- [ ] LCP < 2s
- [ ] FID < 100ms
- [ ] JS bundle (gzip) < 450KB
- [ ] 1000+ 行表格虚拟滚动不卡
- [ ] 图表渲染 < 500ms

---

## 九、Claude Code 执行约束

```
1. 按 Phase 顺序执行，禁止跨 Phase 并行修改
2. 每个 Step 完成后运行: npm run build && npm test
3. 新建组件用新文件名(dark-*/apple-* 前缀)，不直接覆盖旧文件
4. 旧 glass-* 组件在全部迁移完毕后批量删除
5. i18n key 保持不变，只改视觉不改文案
6. commit 格式: feat(design): redesign [page-name] with dark theme
7. 遇到不确定的设计决策时，参考本文档第三节"参考图特征"
8. 如果某个页面改造量过大(>300行变动)，拆分为多个 commit
```

---

*文档版本: v2.0 | 目标视觉: Socials-style Dark Dashboard | 2026-06-28*
