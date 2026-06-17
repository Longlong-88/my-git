# AI Cost Control Expert — 前端重构架构方案

## 技术栈

| 层 | 选型 | 理由 |
|---|------|------|
| 框架 | React 18 + TypeScript (strict) | 类型安全、生态丰富 |
| 构建 | Vite 6 | 极速 HMR、ESBuild |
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

## 设计系统：Apple Glassmorphism

### 核心 Token

```css
:root {
  /* 玻璃基底 */
  --glass-bg: rgba(255, 255, 255, 0.72);
  --glass-bg-dark: rgba(28, 28, 30, 0.72);
  --glass-border: rgba(255, 255, 255, 0.12);
  --glass-shadow: 0 8px 32px rgba(0, 0, 0, 0.04);
  --glass-blur: saturate(180%) blur(20px);

  /* 排版 — SF 风格 */
  --font-sans: 'Inter', 'SF Pro Display', -apple-system, sans-serif;
  --font-mono: 'SF Mono', 'JetBrains Mono', monospace;

  /* 圆角 — Apple 连续曲线 */
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --radius-xl: 20px;

  /* 色彩 — 硅谷蓝 */
  --accent: #0071e3;
  --accent-light: #3395ff;

  /* 间距 */
  --spacing-unit: 4px;
}
```

### 毛玻璃实现

```css
.glass-surface {
  background: var(--glass-bg);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--glass-shadow);
}
```

### 动效原则
- 页面切换：200ms ease-out opacity + translateY(4px)
- Hover：150ms ease-out scale(1.02) + shadow increase
- 数据加载：骨架屏 → 内容 fade in
- 数字更新：CSS transition on number change

---

## 路由架构

```
/login                          # 登录页（无侧边栏）
/                               # Dashboard 总览
/sessions                       # 会话列表
/sessions/:id                   # 会话详情
/projects                       # 项目列表
/projects/:name                 # 项目详情
/analysis                       # 分析洞察（推荐/节省/趋势/异常）
/analytics                      # 高级分析（归因/对比/预测）
/optimization                   # 优化规则引擎
/budgets                        # 预算管理
/alerts                         # 告警中心
/organizations                  # 组织管理（多租户）
/settings                       # 系统设置
/monitoring                     # 监控面板
/root-cause                     # 根因分析
/agent                          # AI Agent 控制台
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
            <Route path="sessions" element={<Sessions />} />
            <Route path="sessions/:id" element={<SessionDetail />} />
            <Route path="projects" element={<Projects />} />
            <Route path="projects/:name" element={<ProjectDetail />} />
            <Route path="analysis" element={<Analysis />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="optimization" element={<Optimization />} />
            <Route path="budgets" element={<Budgets />} />
            <Route path="alerts" element={<Alerts />} />
            <Route path="organizations/*" element={<Organizations />} />
            <Route path="settings" element={<Settings />} />
            <Route path="monitoring" element={<Monitoring />} />
            <Route path="root-cause" element={<RootCause />} />
            <Route path="agent" element={<Agent />} />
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
  <Sidebar />           ← 毛玻璃侧边栏，可折叠
  <main>
    <Header />          ← 面包屑 + 搜索 + 用户菜单 + 语言切换
    <Outlet />          ← 页面内容区
  </main>
</AppLayout>
```

### UI 原子组件清单

```
GlassCard        — 毛玻璃卡片容器
GlassPanel       — 大面积玻璃面板（表格/图表载体）
GlassButton      — 3 变体：filled / outlined / ghost
GlassInput       — 毛玻璃输入框
GlassSelect      — 下拉选择
GlassModal       — 毛玻璃弹窗
GlassBadge       — 状态标签
GlassTabs        — 标签切换
GlassToggle      — 开关
GlassTooltip     — 悬浮提示
GlassSkeleton    — 骨架屏
StatsCard        — KPI 数字卡片（大数字 + 趋势箭头）
PageHeader       — 页面标题 + 操作按钮区
EmptyState       — 空数据占位
ErrorState       — 错误重试占位
```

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
- 数字/货币/日期使用 `Intl` API（自动跟随语言格式化）

---

## 项目目录结构

```
frontend/
├── index.html
├── vite.config.ts
├── tsconfig.json
├── tailwind.config.ts
├── postcss.config.js
├── package.json
├── public/
│   └── favicon.svg
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── index.css              # Tailwind + Glass tokens + 全局样式
    ├── vite-env.d.ts
    │
    ├── components/
    │   ├── ui/                # 玻璃原子组件
    │   │   ├── glass-card.tsx
    │   │   ├── glass-button.tsx
    │   │   ├── glass-input.tsx
    │   │   ├── glass-modal.tsx
    │   │   ├── glass-badge.tsx
    │   │   ├── glass-tabs.tsx
    │   │   ├── glass-toggle.tsx
    │   │   ├── glass-skeleton.tsx
    │   │   ├── glass-tooltip.tsx
    │   │   └── index.ts
    │   ├── layout/
    │   │   ├── app-layout.tsx
    │   │   ├── sidebar.tsx
    │   │   ├── header.tsx
    │   │   └── auth-guard.tsx
    │   ├── charts/
    │   │   ├── cost-trend-chart.tsx
    │   │   ├── model-distribution-chart.tsx
    │   │   ├── budget-gauge.tsx
    │   │   ├── savings-chart.tsx
    │   │   └── anomaly-chart.tsx
    │   ├── stats-card.tsx
    │   ├── page-header.tsx
    │   ├── empty-state.tsx
    │   ├── error-state.tsx
    │   └── language-switcher.tsx
    │
    ├── pages/
    │   ├── login.tsx
    │   ├── dashboard.tsx
    │   ├── sessions/
    │   │   ├── index.tsx        # 列表
    │   │   └── detail.tsx       # 详情
    │   ├── projects/
    │   │   ├── index.tsx
    │   │   └── detail.tsx
    │   ├── analysis.tsx
    │   ├── analytics.tsx
    │   ├── optimization.tsx
    │   ├── budgets.tsx
    │   ├── alerts.tsx
    │   ├── organizations.tsx
    │   ├── settings.tsx
    │   ├── monitoring.tsx
    │   ├── root-cause.tsx
    │   └── agent.tsx
    │
    ├── hooks/
    │   ├── use-auth.ts
    │   └── use-media-query.ts
    │
    ├── services/
    │   └── api.ts              # 统一请求封装 + 拦截器
    │
    ├── store/
    │   ├── auth-store.ts
    │   └── sidebar-store.ts
    │
    ├── i18n/
    │   ├── index.ts
    │   ├── locales/
    │   │   ├── zh.json
    │   │   └── en.json
    │   └── resources/
    │       ├── common.ts
    │       ├── dashboard.ts
    │       └── ...
    │
    ├── types/
    │   └── api.ts              # API 响应类型定义
    │
    └── lib/
        └── utils.ts            # cn() classname 合并等
```

---

## 实施步骤（共 7 步）

### 第一步：项目脚手架
- Vite + React + TS 初始化
- Tailwind CSS + PostCSS 配置
- shadcn/ui 初始化
- 路径别名、ESLint、Prettier

### 第二步：设计系统落地
- CSS 玻璃 Token + Tailwind 扩展
- 全部 ui/ 原子组件
- 动效系统

### 第三步：基础设施层
- API 封装（auth 拦截器、token 刷新、错误处理）
- 路由配置
- i18n 中英文词条
- Zustand store
- 布局框架（Sidebar + Header + AuthGuard）

### 第四步：认证 + Dashboard 首页
- 登录页
- KPI 总览卡片
- 趋势图表
- 模型分布饼图

### 第五步：核心业务页面
- 会话列表 + 详情
- 项目列表 + 详情
- 预算管理（CRUD + 仪表）

### 第六步：分析引擎页面
- 分析洞察（建议/节省/趋势/异常）
- 高级分析（归因/对比/预测）
- 优化规则引擎

### 第七步：系统功能 + 打磨
- 组织管理（多租户）
- 设置 + 监控
- 根因分析 + AI Agent
- 响应式适配 + 动效微调
