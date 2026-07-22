# AI Cost Control Expert — 前端架构方案

> 最后更新：2026-06-27 · Apple HIG v2 重构完成

## 技术栈

| 层 | 选型 | 理由 |
|---|------|------|
| 框架 | React 19 + TypeScript (strict) | 类型安全、生态丰富 |
| 构建 | Vite 8 | 极速 HMR、ESBuild |
| 样式 | Tailwind CSS 4 + CSS Variables | 原子化 + 动态主题 |
| 组件库 | shadcn/ui (Radix primitives) | 无头组件、完全可定制 |
| 路由 | React Router v7 | 数据加载、嵌套布局 |
| 数据请求 | TanStack Query v5 | 缓存、去重、乐观更新 |
| 状态管理 | Zustand | 轻量、TS 友好 |
| 图表 | Recharts 2 | 声明式、React 原生 |
| 动画 | Framer Motion | 布局动画、手势 |
| 图标 | Lucide React | 一致性、树摇 |
| 国际化 | i18next + react-i18next | 中英双语 |
| 表格 | @tanstack/react-table | 排序、筛选、分页 |

---

## 设计系统：Apple HIG v2

遵循 Apple Human Interface Guidelines，使用纯白卡片 + 微阴影 + 蓝色强调色。

### 核心原则

- **卡片**: `bg-white dark:bg-[#1c1c1e]` + `border border-black/[0.05]` + `rounded-2xl` + 微阴影
- **主色调**: `#007AFF`（蓝色），`#34C759`（绿色），`#FF3B30`（红色），`#FF9500`（橙色）
- **字体**: SF Pro Display（标题）+ SF Pro Text（正文），四档 token（display/title/body/caption）
- **圆角**: 小元素 8px，卡片 12-16px
- **阴影**: 统一使用 `shadow-[0_1px_3px_rgba(0,0,0,0.04)]`
- **间距**: 4px 基础网格（4/8/12/16/20/24/32/40/48/64）

### 禁止效果

- `glass-sheen`（扫光效果）
- `ripple`（Material 风格波纹）
- `backdrop-filter > 8px` 过度模糊
- 彩色渐变边框
- 弹簧/弹性动画（modal 除外）

### CSS 架构

7 层 `@layer` 架构：tokens → themes → base → effects → animations → components → utilities

---

## 路由架构

```
/login                          # 登录页（无侧边栏）
/                               # Dashboard 总览
/sessions                       # 会话列表
/sessions/:id                   # 会话详情
/projects                       # 项目列表
/projects/:name                 # 项目详情
/analysis                       # 分析洞察
/analytics                      # 高级分析
/optimization                   # 优化规则引擎
/budgets                        # 预算管理
/alerts                         # 告警中心
/organizations                  # 组织管理
/settings                       # 系统设置
/monitoring                     # 监控面板
/root-cause                     # 根因分析
/agent                          # AI Agent 控制台
/chat                           # 智能问答
```

---

## 组件树

```
<App>
  <I18nextProvider>
    <QueryClientProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<AuthGuard><AppLayout /></AuthGuard>}>
            <Route index element={<Dashboard />} />
            ...（17 个页面路由）
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </I18nextProvider>
</App>
```

### AppLayout 结构

```
<AppLayout>
  <Sidebar />           ← 可折叠侧边栏，Apple 风格选中态
  <main>
    <Header />          ← 搜索 + 快捷键 + 通知 + 用户菜单
    <Outlet />          ← 页面内容区，max-w-[1440px]
  </main>
</AppLayout>
```

### UI 组件清单

```
Apple 风格组件（v2 新增）:
  AppleCard        — 白底卡片容器
  AppleButton      — 3 变体：filled / outlined / ghost
  AppleInput       — 细边框输入框 + 蓝色焦点环
  AppleSelect      — 原生 select + ChevronDown 图标
  AppleTable       — 斑马纹表格 + 表头小号大写
  AppleTabs        — iOS SegmentedControl 风格

保留组件（兼容 + 业务需要）:
  GlassCard        — 卡片容器（默认 Apple 风格，glass 模式向后兼容）
  GlassModal       — 弹窗
  GlassBadge       — 状态标签（success/warning/danger/info/neutral）
  GlassTabs        — 标签切换
  GlassSkeleton    — 骨架屏
  KpiCard          — KPI 数字卡片
  StatusBadge      — 会话状态指示
  DataTable        — 数据表格（排序/搜索/分页）
  Pagination       — 分页控件
  SegmentedControl — 分段控件

已删除（v1 遗留）:
  GlassButton → AppleButton
  GlassInput  → AppleInput
  GlassToggle → 已移除（零引用）
  useRipple   → 已移除（零引用）
```

---

## 动效系统

| 交互 | 效果 | 时长 |
|------|------|------|
| 页面入场 | opacity + translateY(8px→0) | 300ms ease [0.25,0.1,0.25,1] |
| Button hover | scale(1.02) + 背景加深 | 150ms ease |
| Button press | scale(0.98) | 100ms |
| Card hover | shadow 加深 | 200ms |
| 数据刷新 | 数字 scale 弹跳 | 400ms |
| 列表交错 | 子元素 delay(i×50ms) | 400ms total |

---

## 数据流架构

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────┐
│  React UI   │────▶│  TanStack Query   │────▶│  FastAPI     │
│  Components │     │  (cache layer)    │     │  /api/v1/*   │
│             │◀────│                   │◀────│              │
└─────────────┘     └──────────────────┘     └─────────────┘
       │                      │
       ▼                      ▼
┌─────────────┐     ┌──────────────────┐
│  Zustand    │     │  localStorage    │
│  (auth, UI) │     │  (tokens, i18n)  │
└─────────────┘     └──────────────────┘
```

---

## 国际化策略

- `i18next` + `react-i18next`
- 命名空间按页面拆分（`dashboard`, `sessions`, `common`）
- 默认语言检测：`navigator.language` → 中文/英文
- 语言切换持久化到 localStorage
- 数字/货币/日期使用 `Intl` API

---

## 项目目录结构

```
frontend/
├── index.html
├── vite.config.ts
├── tsconfig.json
├── package.json
├── public/
│   └── favicon.svg
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── index.css              # 7 层 @layer CSS 架构
    ├── vite-env.d.ts
    │
    ├── components/
    │   ├── ui/                # Apple 风格 + 兼容组件
    │   │   ├── apple-card.tsx
    │   │   ├── apple-button.tsx
    │   │   ├── apple-input.tsx
    │   │   ├── apple-select.tsx
    │   │   ├── apple-table.tsx
    │   │   ├── apple-tabs.tsx
    │   │   ├── glass-card.tsx
    │   │   ├── glass-modal.tsx
    │   │   ├── glass-badge.tsx
    │   │   ├── glass-tabs.tsx
    │   │   ├── glass-skeleton.tsx
    │   │   ├── data-table.tsx
    │   │   ├── kpi-card.tsx
    │   │   ├── status-badge.tsx
    │   │   ├── segmented-control.tsx
    │   │   ├── pagination.tsx
    │   │   └── index.ts
    │   ├── layout/
    │   │   ├── app-layout.tsx
    │   │   ├── sidebar.tsx
    │   │   ├── header.tsx
    │   │   └── auth-guard.tsx
    │   ├── charts/
    │   │   ├── cost-trend-chart.tsx
    │   │   └── model-distribution-chart.tsx
    │   ├── settings/
    │   ├── stats-card.tsx
    │   ├── page-meta.tsx
    │   ├── page-header.tsx
    │   ├── empty-state.tsx
    │   ├── status-display.tsx
    │   ├── error-boundary.tsx
    │   └── language-switcher.tsx
    │
    ├── pages/
    │   ├── login.tsx
    │   ├── dashboard.tsx
    │   ├── chat.tsx
    │   ├── not-found.tsx
    │   ├── sessions/
    │   ├── projects/
    │   ├── analysis.tsx
    │   ├── analytics.tsx
    │   ├── optimization.tsx
    │   ├── budgets.tsx
    │   ├── alerts.tsx
    │   ├── organizations.tsx
    │   ├── settings.tsx
    │   ├── monitoring.tsx
    │   ├── root-cause.tsx
    │   ├── routing.tsx
    │   └── agent.tsx
    │
    ├── hooks/
    ├── services/
    │   └── api.ts
    ├── store/
    ├── i18n/
    ├── types/
    ├── styles/                 # CSS token/theme/effect/animation
    └── lib/
```

---

## 构建与质量

| 指标 | 状态 |
|------|------|
| TypeScript | `tsc --noEmit` 零错误 |
| 构建 (Vite) | ~1.3s，主 bundle 470KB（gzip 143KB） |
| 测试 (Vitest) | 19 文件 / 251 测试全部通过 |
| ESLint | 33 预存问题（非本次重构引入） |
