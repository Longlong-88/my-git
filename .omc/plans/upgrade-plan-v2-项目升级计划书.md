---
title: AI Cost Control Expert — v2.0 项目升级计划书
version: v2.0
author: AI Cost Control Team
created: 2026-06-23
updated: 2026-06-23
status: 📋 待评审
framework: Google Design Doc + OKR
tags: [upgrade, v2, google-framework, full-stack]
---

# AI Cost Control Expert — v2.0 项目升级计划书

> 按 Google 设计文档框架撰写，覆盖前端、后端、基础设施、测试四大板块的全面升级计划。

---

## 目录

1. [执行摘要](#1-执行摘要)
2. [目标与关键结果 OKRs](#2-目标与关键结果-okrs)
3. [当前状态基线](#3-当前状态基线)
4. [升级总览 — 四大板块](#4-升级总览--四大板块)
5. [板块 A：前端升级计划](#5-板块-a前端升级计划)
6. [板块 B：后端升级计划](#6-板块-b后端升级计划)
7. [板块 C：基础设施升级计划](#7-板块-c基础设施升级计划)
8. [板块 D：质量保障升级计划](#8-板块-d质量保障升级计划)
9. [阶段化路线图](#9-阶段化路线图)
10. [风险与缓解](#10-风险与缓解)
11. [替代方案被拒原因](#11-替代方案被拒原因)
12. [附录](#12-附录)

---

## 1. 执行摘要

### 1.1 项目定位

AI Cost Control Expert 是市场上**唯一以「成本下降」为北极星指标**的 LLM API 管理工具。当前 v1.0 已完成 12 个迭代阶段，拥有 1310 个后端测试、18 个前端页面、22 个 API 路由模块，已在 Docker 环境中通过部署验证。

### 1.2 升级动机

| 维度 | v1.0 现状 | v2.0 目标 |
|------|-----------|-----------|
| 数据库 | SQLite（单机） | PostgreSQL + Redis（生产级） |
| 前端 UI | Apple Glassmorphism v1 | 精细化 Glassmorphism v2 + 完整动效体系 |
| 用户体验 | 基础功能可用 | 流畅交互动效、智能提示、快捷键体系 |
| 可观测性 | Prometheus 部分集成 | 完整三件套（Prometheus + Grafana + Sentry） |
| 安全 | JWT + RBAC 基础 | OWASP Top 10 防护 + 渗透测试 |
| 性能 | 未系统优化 | 缓存体系 + 查询优化 + CDN |
| 测试 | 1310 后端测试 | 1300+ 测试 + E2E + 安全测试 |
| 商业化 | 订阅/License 骨架 | 完整支付 + 用量计量 + 账单系统 |

### 1.3 核心原则

1. **渐进式升级** — 每个阶段可独立交付，不阻塞现有功能
2. **质量不可妥协** — 每个阶段必须通过全量测试 + 代码审查
3. **用户体验驱动** — 每个前端改动必须有可感知的体验提升
4. **向后兼容** — API v1 端点保持可用，新端点走 v2

---

## 2. 目标与关键结果 OKRs

### 2.1 总体目标

> **在保持 v1.0 全部功能的前提下，将产品从「功能完整」提升至「生产就绪 + 体验卓越」，具备面向付费客户交付的能力。**

### 2.2 关键结果（Key Results）

| # | 关键结果 | 衡量标准 | 优先级 |
|---|---------|---------|--------|
| KR1 | PostgreSQL 迁移完成，100% 数据迁移通过 | Alembic 迁移脚本全覆盖 + 零数据丢失 | **P0** |
| KR2 | Redis 缓存层上线，热点查询延迟 <50ms | L1+L2 缓存命中率 >80% | **P0** |
| KR3 | 前端 UI 全面升级，Lighthouse 评分 >90 | Performance/Accessibility/Best Practices/SEO | **P0** |
| KR4 | 完整可观测性栈上线 | Prometheus + Grafana + Sentry 全功能 | **P1** |
| KR5 | 测试覆盖率达到 1300+，含 E2E | 单元 + 集成 + 契约 + E2E + 安全 | **P1** |
| KR6 | API 性能：P95 延迟 <200ms | 全端点压测通过 500 并发 | **P1** |
| KR7 | 前端动效体系与微观交互完善 | Framer Motion 动效覆盖率 >80% 交互点 | **P1** |
| KR8 | 商业化体系完整可用 | 支付 + 账单 + 用量限额闭环 | **P2** |
| KR9 | 国际化与无障碍达到 AA 级 | WCAG 2.1 AA + 3 语言支持 | **P2** |
| KR10 | 安全审计通过，零高危漏洞 | OWASP Top 10 + 渗透测试 | **P2** |

---

## 3. 当前状态基线

### 3.1 后端基线

| 指标 | 数值 |
|------|------|
| API 路由模块 | 22 个（覆盖 20 个域） |
| API 端点 | ~116 个 |
| Pydantic Schema 文件 | 17 个 / ~80 个模型 |
| ORM 模型 | 21 个 |
| 服务模块 | 10 个 Service 类 |
| 分析引擎模块 | 10 个 |
| 核心基础设施模块 | 16 个 |
| 数据库 | SQLite WAL 模式 |
| 缓存 | L1 内存 LRU 可用，L2 Redis 配置存在但未充分测试 |
| 测试 | 1310 个（777 单元 + 288 集成 + 1 契约 + 8 性能） |
| 代码质量 | Ruff ✅ · Mypy ✅ |
| 中间件 | CORS / GZip / 限流 / 日志 / Sentry / 幂等 / 超时 / Prometheus |

### 3.2 前端基线

| 指标 | 数值 |
|------|------|
| 页面 | 18 个（含登录 + 404） |
| 布局组件 | 3 个（AppLayout / Sidebar / Header） |
| 通用组件 | 9 个（PageHeader / StatsCard / StatusDisplay 等） |
| 玻璃 UI 组件 | 10 个（GlassCard / GlassButton / GlassModal 等） |
| 基础 UI 组件 | 16 个（Button / Input / Dialog / Table 等） |
| 图表组件 | 3 个（CostTrend / ModelDistribution / BudgetGauge） |
| 自定义 Hooks | 15+ 个 |
| 状态管理 | Zustand v5 + TanStack Query v5 |
| UI 库 | @base-ui/react v1.5 + Tailwind CSS v4 + Framer Motion v12 |
| i18n | 2 语言（en / zh）· ~300+ keys |
| 测试 | ~50-60 个 Vitest + 1 个 Playwright E2E |

### 3.3 当前架构图

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend (React 19)                    │
│  Pages (18) ← Hooks (15+) ← Services/API ← Store (2)    │
│  Glass UI (10) ← Base UI (16) ← Charts (3)              │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP/SSE
┌──────────────────────┴──────────────────────────────────┐
│                  API Gateway (FastAPI)                    │
│  Middleware (8) → Routers (22) → Dependencies            │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────┴──────────────────────────────────┐
│              Service Layer (10 services)                  │
│  ModelRouter · Optimization · Analytics · Agent · Chat   │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────┴──────────────────────────────────┐
│            Core Layer (16 modules)                        │
│  Database · Security · Cache · RateLimit · Pricing       │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────┴──────────────────────────────────┐
│         Data Layer (SQLite → PostgreSQL)                  │
│  21 ORM Models · 11 Repos · 9 Query Modules               │
└─────────────────────────────────────────────────────────┘
```

---

## 4. 升级总览 — 四大板块

```
┌────────────────────────────────────────────────────────────┐
│                      v2.0 升级全景                          │
├────────────────┬────────────────┬──────────────┬───────────┤
│   板块 A：前端   │   板块 B：后端   │ 板块 C：基础设施│ 板块 D：质量 │
│   (UX/UI 升级)  │  (架构升级)     │  (运维升级)    │ (测试升级)  │
├────────────────┼────────────────┼──────────────┼───────────┤
│ • 设计系统 v2   │ • PostgreSQL   │ • Docker 生产化│ • E2E 测试  │
│ • 动效体系      │ • Redis 缓存    │ • K8s 部署    │ • 安全测试  │
│ • 微交互        │ • API v2       │ • CI/CD 完善  │ • 性能测试  │
│ • 数据可视化    │ • WebSocket    │ • 监控告警    │ • 无障碍测试│
│ • 用户体验流程  │ • 查询优化     │ • 日志聚合    │ • 回归测试  │
│ • 无障碍 A11y   │ • 安全加固     │ • 灾备方案    │ • 契约测试  │
│ • 国际化 i18n   │ • 商业化完善   │ • 成本监控    │ • 覆盖率提升│
└────────────────┴────────────────┴──────────────┴───────────┘
```

---

## 5. 板块 A：前端升级计划 — CSS 深度美化工程

> **核心理念**：CSS 是第一美化语言。不依赖 JS 动画库、不依赖图片素材，用纯 CSS 实现 90% 的视觉美化效果。Framer Motion 仅用于复杂交互编排，静态视觉和微交互全部由 CSS 承载。

---

### 5.1 CSS 架构重组 — 从单文件到设计系统

#### 5.1.1 当前问题

- 全站 CSS 集中在单一 `index.css`（415 行），随升级推进将迅速膨胀至 2000+ 行
- 设计 Token 与组件样式混杂，修改一个色值需要全局搜索
- 缺乏层级化的样式组织，新开发者难以定位样式来源
- 无 CSS 级别的「组件变体」管理，导致 Tailwind 类名堆砌

#### 5.1.2 目标 CSS 架构

```
frontend/src/styles/
├── index.css                    # 入口：@import 聚合所有模块
│
├── tokens/                      # 🔵 Layer 0：设计原子（无输出，仅定义变量）
│   ├── _colors-oklch.css        #   OKLCH 完整色板 — 亮/暗 2 套，每套 25 个语义色
│   ├── _elevation.css           #   5 层标高 (z-index + shadow + blur 联动)
│   ├── _typography.css          #   字体族 / 字号阶梯 / 行高比 / 可变字重映射
│   ├── _spacing.css             #   4px 基准间距体系 (xs→5xl)
│   ├── _radii.css               #   圆角阶梯 (2px → 9999px)
│   ├── _motion.css              #   CSS 自定义缓动函数 / 时长阶梯 / 动效层级
│   └── _breakpoints.css         #   响应式断点 + Container Query 容器宽度变量
│
├── themes/                      # 🟢 Layer 1：主题引擎
│   ├── _light.css               #   亮色主题 CSS 自定义属性
│   ├── _dark.css                #   暗色主题 CSS 自定义属性
│   ├── _high-contrast.css       #   高对比度辅助主题 (无障碍)
│   └── _colorblind.css          #   色盲友好主题覆盖
│
├── base/                        # 🟡 Layer 2：基础重置与全局样式
│   ├── _reset.css               #   现代 CSS Reset (基于 Andy Bell/Elad Shechter)
│   ├── _root.css                #   :root 全局变量 + body 背景系统
│   ├── _typography-base.css     #   标题/段落/列表/引用 基础排版
│   ├── _focus.css               #   全局焦点可见系统 (focus-visible + focus-ring)
│   ├── _selection.css           #   ::selection 品牌色
│   ├── _scrollbar.css           #   全局滚动条美化 (Webkit + Firefox)
│   └── _print.css               #   打印样式 (成本报告打印优化)
│
├── effects/                     # 🟠 Layer 3：视觉效果引擎
│   ├── _glass-surfaces.css      #   5 层玻璃态 (S0→S4) + 边框光泽 + 噪点纹理
│   ├── _shadows.css             #   阴影层级系统 (微影/近影/中影/远影/光环)
│   ├── _gradients.css           #   品牌渐变库 (线性/径向/锥形/网格渐变)
│   ├── _backdrop-effects.css    #   高级 backdrop-filter 组合 (模糊+饱和度+亮度+对比度)
│   ├── _noise-textures.css      #   SVG 噪点纹理叠加 (grain/noise/frost)
│   ├── _lighting.css            #   拟物光源效果 (顶部高光/边缘光/环境光点)
│   └── _borders.css             #   边框艺术 (渐变边框/光泽边框/内部高光线)
│
├── animations/                  # 🔴 Layer 4：纯 CSS 动效库
│   ├── _keyframes.css           #   全局 @keyframes 注册表 (25+ 动画)
│   ├── _transitions.css         #   过渡工具类 (fade/scale/slide 预设)
│   ├── _micro-interactions.css  #   微交互库 (hover/press/focus 响应)
│   ├── _scroll-driven.css       #   滚动驱动动画 (animation-timeline: scroll)
│   ├── _shimmer.css             #   骨架屏闪烁 + 金属光泽扫过
│   ├── _particles.css           #   CSS 粒子效果 (浮动光点/气泡)
│   └── _page-transitions.css    #   视图过渡 (View Transitions API + 降级)
│
├── components/                  # 🟣 Layer 5：组件样式表
│   ├── _glass-card.css          #   GlassCard / GlassPanel 变体
│   ├── _glass-button.css        #   GlassButton 状态机 (idle/hover/active/loading/success)
│   ├── _glass-input.css         #   GlassInput 聚焦/校验/清除 状态
│   ├── _glass-modal.css         #   模态框 弹出/关闭 动效 + 遮罩层
│   ├── _glass-badge.css         #   语义徽章 (success/warning/danger/info/neutral)
│   ├── _glass-tabs.css          #   标签页指示器滑动 + 内容区过渡
│   ├── _sidebar.css             #   侧边栏 折叠/展开/移动端覆盖
│   ├── _charts.css              #   图表容器 + Tooltip 玻璃态样式
│   ├── _data-table.css          #   数据表格 排序/筛选/固定列/行选择
│   ├── _stats-card.css          #   KPI 卡片 + 数字跳动
│   ├── _toast.css               #   通知 Toast 出入动效 + 类型图标
│   ├── _dropdown.css            #   下拉菜单 展开/收起 + 嵌套子菜单
│   ├── _tooltip.css             #   提示框 4 方向定位 + 箭头
│   ├── _empty-state.css         #   空状态插画容器
│   ├── _skeleton.css            #   骨架屏布局感知 (text/card/chart/circle)
│   └── _progress.css            #   进度条/仪表盘/步骤指示器
│
├── layouts/                     # 🔵 Layer 6：布局系统
│   ├── _grid-app.css            #   应用级 CSS Grid 布局 (侧边栏+主内容+详情面板)
│   ├── _grid-dashboard.css      #   仪表盘响应式网格 (KPI卡片/图表/列表)
│   ├── _container-queries.css   #   容器查询 — 组件级响应式
│   └── _page-shell.css          #   页面外壳 (header + content + footer 粘性布局)
│
└── utilities/                   # ⚪ Layer 7：工具类 (Tailwind 补充)
    ├── _responsive-helpers.css  #   响应式显示/隐藏
    ├── _reduced-motion.css      #   prefers-reduced-motion 全局降级
    └── _debug.css               #   开发环境布局调试线 (可切换)
```

#### 5.1.3 分层加载顺序与优先级

```css
/* index.css — 唯一入口 */
@layer tokens, themes, base, effects, animations, components, layouts, utilities;

@import url("./tokens/_colors-oklch.css") layer(tokens);
@import url("./tokens/_elevation.css") layer(tokens);
/* ... 其余 tokens */
@import url("./themes/_light.css") layer(themes);
/* ... 其余主题 */
/* ... 逐层导入 */
```

**设计原则**：
- `tokens` 层仅定义 `--var`，零 CSS 规则输出
- `themes` 层覆盖 tokens 变量值，实现主题切换
- `base` 层提供元素默认样式
- `effects` 层定义可复用视觉工具类 (`.glass-surface`, `.shadow-glow`)
- `animations` 层定义 `@keyframes` 和动效工具类
- `components` 层用 `@layer components` 包裹，可被 Tailwind 工具类覆盖
- `layouts` 层定义页面级布局
- `utilities` 层提供最后的微调工具

---

### 5.2 色彩系统深度升级 — OKLCH 全色域

#### 5.2.1 当前问题

- 色板仅 5 个图表色 + 4 个语义色，覆盖场景不足
- 品牌色仅单一蓝色，缺乏同类色变体（hover/active/disabled）
- 暗色模式下图表色区分度不足（亮度跨度过窄）

#### 5.2.2 升级方案

**A. 完整 OKLCH 语义色板（25 色 × 2 主题 = 50 色值）**

```css
/* tokens/_colors-oklch.css — 亮色主题 */

:root {
  /* ═══ 品牌色系 (Brand Blue) ═══ */
  --brand-50:  oklch(0.97 0.01 255);
  --brand-100: oklch(0.93 0.03 255);
  --brand-200: oklch(0.85 0.06 255);
  --brand-300: oklch(0.75 0.10 255);
  --brand-400: oklch(0.65 0.15 253);
  --brand-500: oklch(0.55 0.20 250);   /* 主品牌色 #0071e3 映射 */
  --brand-600: oklch(0.45 0.22 248);
  --brand-700: oklch(0.35 0.20 245);
  --brand-800: oklch(0.25 0.15 242);
  --brand-900: oklch(0.18 0.10 240);

  /* ═══ 中性灰阶 (Neutral) ═══ */
  --neutral-50:  oklch(0.985 0 0);
  --neutral-100: oklch(0.95 0 0);
  --neutral-200: oklch(0.90 0 0);
  --neutral-300: oklch(0.82 0 0);
  --neutral-400: oklch(0.72 0 0);
  --neutral-500: oklch(0.60 0 0);
  --neutral-600: oklch(0.48 0 0);
  --neutral-700: oklch(0.35 0 0);
  --neutral-800: oklch(0.22 0 0);
  --neutral-900: oklch(0.13 0 0);

  /* ═══ 语义色 — 成功 (Green) ═══ */
  --success-100: oklch(0.95 0.04 164);
  --success-300: oklch(0.80 0.08 162);
  --success-500: oklch(0.60 0.14 160);
  --success-700: oklch(0.40 0.12 158);

  /* ═══ 语义色 — 警告 (Amber/Orange) ═══ */
  --warning-100: oklch(0.96 0.04 84);
  --warning-300: oklch(0.88 0.10 82);
  --warning-500: oklch(0.78 0.16 80);
  --warning-700: oklch(0.55 0.14 75);

  /* ═══ 语义色 — 危险 (Red) ═══ */
  --danger-100: oklch(0.95 0.03 25);
  --danger-300: oklch(0.80 0.08 24);
  --danger-500: oklch(0.58 0.24 27);
  --danger-700: oklch(0.40 0.18 26);

  /* ═══ 语义色 — 信息 (Cyan/Sky) ═══ */
  --info-100: oklch(0.95 0.03 230);
  --info-300: oklch(0.82 0.06 228);
  --info-500: oklch(0.60 0.12 227);
  --info-700: oklch(0.40 0.08 225);

  /* ═══ 语义色 — 紫色 (Purple — 高级功能/Agent) ═══ */
  --purple-100: oklch(0.95 0.03 300);
  --purple-300: oklch(0.82 0.08 298);
  --purple-500: oklch(0.62 0.18 295);
  --purple-700: oklch(0.42 0.14 292);

  /* ═══ 图表色板 10 色 (OKLCH 均匀色相分布) ═══ */
  --chart-1:  oklch(0.62 0.20 255);   /* Blue */
  --chart-2:  oklch(0.62 0.18 160);   /* Green */
  --chart-3:  oklch(0.62 0.18 80);    /* Amber */
  --chart-4:  oklch(0.62 0.18 25);    /* Red */
  --chart-5:  oklch(0.62 0.18 295);   /* Purple */
  --chart-6:  oklch(0.62 0.18 195);   /* Teal */
  --chart-7:  oklch(0.62 0.18 45);    /* Orange */
  --chart-8:  oklch(0.62 0.18 330);   /* Pink */
  --chart-9:  oklch(0.62 0.12 270);   /* Indigo */
  --chart-10: oklch(0.62 0.12 120);   /* Lime */
}

/* 暗色主题覆盖：每个色值亮度 +15%，饱和度微调 +5% */
.dark {
  /* 图表色在暗色模式下提升亮度以提高对比度 */
  --chart-1:  oklch(0.72 0.18 255);
  --chart-2:  oklch(0.72 0.16 160);
  /* ... 其余同理 */
}
```

**B. CSS `color-mix()` 动态色彩生成**

不在 tokens 中预定义所有变体，而是用 `color-mix()` 动态生成：

```css
/* 按钮 hover 态 = 品牌色 + 10% 白色 */
.glass-button:hover {
  background: color-mix(in oklch, var(--brand-500), white 10%);
}

/* 边框色 = 前景色 10% 透明度 */
.glass-card {
  border-color: color-mix(in oklch, var(--foreground), transparent 90%);
}

/* 文字次级色 = 前景色 + 40% 背景色 */
.text-secondary {
  color: color-mix(in oklch, var(--foreground), var(--background) 40%);
}
```

**C. `accent-color` 原生表单主题色**

```css
:root {
  accent-color: var(--brand-500);
}
/* 所有原生表单控件 (checkbox/radio/range/progress) 自动着色 */
```

---

### 5.3 玻璃态深度进化 — 5 层标高 + 高级纹理

#### 5.3.1 当前问题

- 仅 3 层标高 (S1/S2/S3)，层次感不够细腻
- 玻璃态缺少「材质感」——看起来像纯色半透明而非真正的磨砂玻璃
- 缺少边框光泽（glass edge highlight），在浅色背景上玻璃卡与背景融为一体
- 暗色模式下玻璃态过低，缺乏「发光感」

#### 5.3.2 五层标高系统

```
S0  ── 页面背景（无玻璃，仅为径向渐变环境光）
S1  ── 内容卡片 / 侧边栏（最基础玻璃层，60% 不透明度，16px 模糊）
S2  ── 悬浮面板 / 下拉菜单（78% 不透明度，24px 模糊，微阴影）
S3  ── 模态框 / 对话框（88% 不透明度，32px 模糊，强阴影）
S4  ── Toast / Tooltip / 弹出层（92% 不透明度，48px 模糊，最高对比度）
```

**CSS 实现核心技术**：

```css
/* effects/_glass-surfaces.css */

/* ═══ S1: 内容卡片 ═══ */
.glass-s1 {
  /* 多层背景叠加 — 实现「磨砂玻璃 + 噪点」质感 */
  background:
    /* 层1: SVG 噪点纹理 (base64 内联，仅 200 bytes) */
    url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.03'/%3E%3C/svg%3E"),
    /* 层2: 半透明主色 */
    linear-gradient(
      135deg,
      var(--s1-bg),
      color-mix(in oklch, var(--s1-bg), var(--glass-tint) 50%)
    );
  /* 磨砂模糊 */
  backdrop-filter: var(--s1-blur);
  -webkit-backdrop-filter: var(--s1-blur);
  /* 边缘高光线 — 模拟玻璃厚度 */
  border: 1px solid var(--s1-border);
  /* 内发光 — 顶部光源模拟 */
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.12),   /* 顶部高光线 */
    inset 0 -1px 0 rgba(0, 0, 0, 0.04),         /* 底部阴影线 */
    var(--s1-shadow);                            /* 外部投影 */
  border-radius: var(--radius-xl);
  /* GPU 加速 */
  transform: translateZ(0);
  will-change: transform;
}

/* 暗色模式下的微妙调整 */
.dark .glass-s1 {
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.06),   /* 更微妙的高光线 */
    inset 0 -1px 0 rgba(0, 0, 0, 0.20),         /* 更深的底部阴影 */
    var(--s1-shadow);
}

/* ═══ S2: 悬浮面板 ═══ */
.glass-s2 {
  background:
    url("data:image/svg+xml,...噪点纹理..."),
    linear-gradient(
      135deg,
      var(--s2-bg),
      color-mix(in oklch, var(--s2-bg), var(--glass-tint) 60%)
    );
  backdrop-filter: var(--s2-blur);
  -webkit-backdrop-filter: var(--s2-blur);
  border: 1px solid var(--s2-border);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.15),
    inset 0 0 0 1px rgba(255, 255, 255, 0.04),  /* 第二层内边框 */
    var(--s2-shadow);
  border-radius: var(--radius-xl);
}

/* ═══ S3: 模态框 ═══ */
.glass-s3 {
  background:
    url("data:image/svg+xml,...噪点纹理..."),
    linear-gradient(
      160deg,                                    /* 更倾斜的光源角度 */
      var(--s3-bg),
      color-mix(in oklch, var(--s3-bg), var(--glass-tint) 70%)
    );
  backdrop-filter: var(--s3-blur);
  -webkit-backdrop-filter: var(--s3-blur);
  border: 1px solid var(--s3-border);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.18),
    inset 0 0 0 1px rgba(255, 255, 255, 0.06),
    0 0 0 1px rgba(0, 0, 0, 0.03),             /* 最外层微边框 */
    var(--s3-shadow);
  border-radius: var(--radius-2xl);
}

/* ═══ S4: Toast / Tooltip ═══ */
.glass-s4 {
  background:
    linear-gradient(
      150deg,
      var(--s3-bg),
      color-mix(in oklch, var(--s3-bg), var(--glass-tint) 80%)
    );
  backdrop-filter: var(--s3-blur) brightness(1.05);  /* 额外亮度提升 */
  -webkit-backdrop-filter: var(--s3-blur) brightness(1.05);
  border: 1px solid var(--s3-border);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.20),
    0 8px 32px rgba(0, 0, 0, 0.15),
    0 2px 8px rgba(0, 0, 0, 0.08);
  border-radius: var(--radius-lg);
}

/* ═══ 光泽扫过效果 (hover 触发) ═══ */
.glass-sheen {
  position: relative;
  overflow: hidden;
}
.glass-sheen::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(
    105deg,
    transparent 40%,
    rgba(255, 255, 255, 0.08) 45%,
    rgba(255, 255, 255, 0.15) 50%,
    rgba(255, 255, 255, 0.08) 55%,
    transparent 60%
  );
  background-size: 200% 100%;
  opacity: 0;
  transition: opacity 0.3s;
  pointer-events: none;
}
.glass-sheen:hover::after {
  opacity: 1;
  animation: sheen-sweep 1.5s ease-in-out infinite;
}
@keyframes sheen-sweep {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
```

#### 5.3.3 噪点纹理系统

不依赖外部图片，用内联 SVG 实现多种纹理：

```css
/* effects/_noise-textures.css */

/* 细砂纹 — 用于卡片背景 */
--noise-grain: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.04'/%3E%3C/svg%3E");

/* 霜纹 — 用于模态框，更明显的磨砂感 */
--noise-frost: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.06'/%3E%3C/svg%3E");

/* 光点纹理 — 用于 hero 区域 */
--noise-sparkle: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='1.2' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.03'/%3E%3C/svg%3E");

/* 应用纹理 */
.glass-grain  { background-image: var(--noise-grain), var(--base-gradient); }
.glass-frost  { background-image: var(--noise-frost), var(--base-gradient); }
.glass-sparkle { background-image: var(--noise-sparkle), var(--base-gradient); }
```

---

### 5.4 CSS 动效工程 — 纯 CSS 动效体系

> 原则：能用 CSS 实现的动效绝不用 JS。Framer Motion 仅用于页面过渡、复杂编排、手势跟随。

#### 5.4.1 缓动函数库（Apple 风格）

```css
/* tokens/_motion.css */

:root {
  /* ═══ CSS 自定义缓动函数 (cubic-bezier) ═══ */
  --ease-apple-default:   cubic-bezier(0.25, 0.1, 0.25, 1);    /* 默认 Apple 曲线 */
  --ease-apple-decel:     cubic-bezier(0.0, 0.0, 0.2, 1);      /* 减速进入 */
  --ease-apple-accel:     cubic-bezier(0.4, 0.0, 1, 1);        /* 加速离开 */
  --ease-spring-snappy:   cubic-bezier(0.35, 0.0, 0.25, 1.3);  /* 弹性回弹 */
  --ease-spring-gentle:   cubic-bezier(0.35, 0.0, 0.15, 1.1);  /* 微弹 */
  --ease-bounce:          cubic-bezier(0.68, -0.55, 0.27, 1.55);/* 弹跳 */
  --ease-smooth:          cubic-bezier(0.4, 0.0, 0.6, 1);       /* 平滑缓入缓出 */

  /* ═══ 动效时长阶梯 ═══ */
  --duration-instant: 80ms;    /* 即时反馈：按钮按下、复选框 */
  --duration-micro:   120ms;   /* 微交互：hover 颜色变化、图标旋转 */
  --duration-quick:   200ms;   /* 快速过渡：开关 toggle、聚焦环 */
  --duration-normal:  300ms;   /* 标准过渡：折叠展开、标签切换 */
  --duration-slow:    500ms;   /* 慢速叙事：页面进入、模态框 */
  --duration-glacial: 800ms;   /* 极慢愉悦：空状态插画、成就解锁 */

  /* ═══ 动效延迟阶梯 ═══ */
  --delay-stagger-xs: 30ms;    /* 列表项交错 */
  --delay-stagger-sm: 50ms;
  --delay-stagger-md: 80ms;
}
```

#### 5.4.2 全局 @keyframes 注册表

```css
/* animations/_keyframes.css — 25+ 预设动画 */

/* ═══ 入场动画 ═══ */
@keyframes fade-in       { from { opacity: 0; } to { opacity: 1; } }
@keyframes fade-in-up    { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
@keyframes fade-in-down  { from { opacity: 0; transform: translateY(-12px); } }
@keyframes fade-in-left  { from { opacity: 0; transform: translateX(-16px); } }
@keyframes fade-in-right { from { opacity: 0; transform: translateX(16px); } }
@keyframes scale-in      { from { opacity: 0; transform: scale(0.96); } to { opacity: 1; transform: scale(1); } }
@keyframes scale-in-up   { from { opacity: 0; transform: scale(0.96) translateY(8px); } }

/* ═══ 持续动画 ═══ */
@keyframes shimmer       { 0% { background-position: -200% 0; } 100% { background-position: 200% 0; } }
@keyframes pulse-glow    { 0%, 100% { box-shadow: 0 0 0 0 var(--brand-accent-ring); } 50% { box-shadow: 0 0 0 8px transparent; } }
@keyframes float         { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
@keyframes spin-slow     { to { transform: rotate(360deg); } }
@keyframes breathe       { 0%, 100% { opacity: 0.5; } 50% { opacity: 1; } }
@keyframes sheen-sweep   { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }
@keyframes border-rotate { to { --border-angle: 360deg; } }

/* ═══ 状态指示动画 ═══ */
@keyframes pulse-dot     { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.5; transform: scale(0.8); } }
@keyframes progress-indeterminate { 0% { transform: translateX(-100%); } 100% { transform: translateX(400%); } }
@keyframes toast-in      { from { opacity: 0; transform: translate3d(16px, -8px, 0) scale(0.96); } }
@keyframes toast-out     { to { opacity: 0; transform: translate3d(16px, -8px, 0) scale(0.96); } }

/* ═══ 装饰动画 ═══ */
@keyframes orb-1 { 0%, 100% { transform: translate(0, 0) scale(1); } 33% { transform: translate(20px, -30px) scale(1.1); } 66% { transform: translate(-10px, 20px) scale(0.9); } }
@keyframes orb-2 { 0%, 100% { transform: translate(0, 0) scale(1); } 33% { transform: translate(-25px, -15px) scale(0.85); } 66% { transform: translate(15px, 25px) scale(1.15); } }
@keyframes orb-3 { 0%, 100% { transform: translate(0, 0) scale(1); } 33% { transform: translate(15px, 25px) scale(1.05); } 66% { transform: translate(-20px, -20px) scale(0.95); } }
```

#### 5.4.3 CSS 过渡工具类

```css
/* animations/_transitions.css */

/* 预设过渡 */
.transition-fade     { transition: opacity var(--duration-quick) var(--ease-apple-default); }
.transition-scale    { transition: transform var(--duration-quick) var(--ease-spring-snappy); }
.transition-colors   { transition: background-color var(--duration-micro), border-color var(--duration-micro), color var(--duration-micro); }
.transition-all      { transition: all var(--duration-normal) var(--ease-apple-default); }

/* 入场动画工具类 (配合 animation-timeline 或 Intersection Observer) */
.animate-fade-in-up {
  animation: fade-in-up var(--duration-slow) var(--ease-apple-decel) both;
}
.animate-scale-in {
  animation: scale-in var(--duration-normal) var(--ease-spring-snappy) both;
}

/* 交错延迟工具类 — 列表子元素自动编排 */
.stagger-children > *:nth-child(1) { animation-delay: 0ms; }
.stagger-children > *:nth-child(2) { animation-delay: 50ms; }
.stagger-children > *:nth-child(3) { animation-delay: 100ms; }
.stagger-children > *:nth-child(4) { animation-delay: 150ms; }
.stagger-children > *:nth-child(5) { animation-delay: 200ms; }
.stagger-children > *:nth-child(6) { animation-delay: 250ms; }
.stagger-children > *:nth-child(7) { animation-delay: 300ms; }
.stagger-children > *:nth-child(8) { animation-delay: 350ms; }
/* 通用公式：通过 CSS 自定义属性控制 */
.stagger-children > * {
  animation-delay: calc(var(--stagger-index, 0) * var(--stagger-delay, 50ms));
}
```

#### 5.4.4 滚动驱动动画（CSS Scroll-Driven Animations）

```css
/* animations/_scroll-driven.css */

/* 滚动淡入 — 元素进入视口时从下方淡入 */
@keyframes scroll-fade-in {
  from { opacity: 0; transform: translateY(24px) scale(0.97); }
  to   { opacity: 1; transform: translateY(0) scale(1); }
}

.scroll-reveal {
  animation: scroll-fade-in linear both;
  animation-timeline: view();
  animation-range: entry 0% entry 100%;
}

/* 视差滚动卡片 — 滚动时卡片轻微上浮 */
@keyframes parallax-float {
  from { transform: translateY(20px); }
  to   { transform: translateY(-20px); }
}

.parallax-card {
  animation: parallax-float linear both;
  animation-timeline: view();
  animation-range: entry 100% exit 0%;
}

/* 进度条跟随滚动 — 页面顶部阅读进度条 */
.reading-progress {
  position: fixed;
  top: 0;
  left: 0;
  height: 3px;
  background: var(--brand-500);
  z-index: 9999;
  transform-origin: left;
  animation: read-progress linear both;
  animation-timeline: scroll(root);
}
@keyframes read-progress {
  from { transform: scaleX(0); }
  to   { transform: scaleX(1); }
}
```

#### 5.4.5 View Transitions API（页面切换动画）

```css
/* animations/_page-transitions.css */

/* 启用跨页面 MPA 过渡 (Chrome 126+) */
@view-transition {
  navigation: auto;
}

/* 自定义过渡动画 */
::view-transition-old(root) {
  animation: fade-out 0.2s var(--ease-apple-accel) both;
}
::view-transition-new(root) {
  animation: fade-in-up 0.35s var(--ease-apple-decel) 0.05s both;
}

/* 命名元素过渡 — 侧边栏不参与动画 */
::view-transition-old(sidebar),
::view-transition-new(sidebar) {
  animation: none;
}

/* 降级方案：不支持 View Transitions 的浏览器回退到 CSS 动画 */
@supports not (view-transition-name: none) {
  .page-transition-fallback {
    animation: fade-in-up 0.35s var(--ease-apple-decel) both;
  }
}
```

---

### 5.5 微交互 CSS 库 — 每个像素的反馈

#### 5.5.1 按钮状态机

```css
/* components/_glass-button.css */

.glass-btn {
  /* ── 基础态 ── */
  --btn-bg: var(--brand-500);
  --btn-text: white;
  --btn-border: transparent;
  --btn-shadow: 0 2px 8px rgba(0, 113, 227, 0.25);

  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.625rem 1.25rem;
  border-radius: var(--radius-md);
  font-weight: 500;
  font-size: 0.875rem;

  background: var(--btn-bg);
  color: var(--btn-text);
  border: 1px solid var(--btn-border);
  box-shadow: var(--btn-shadow);

  /* ── 过渡 ── */
  transition:
    transform var(--duration-micro) var(--ease-spring-snappy),
    box-shadow var(--duration-micro) var(--ease-apple-default),
    background-color var(--duration-micro) var(--ease-apple-default);

  /* ── Hover ── */
  &:hover {
    --btn-bg: color-mix(in oklch, var(--brand-500), white 8%);
    --btn-shadow: 0 4px 16px rgba(0, 113, 227, 0.35);
    transform: translateY(-1px);
    cursor: pointer;
  }

  /* ── Active/Press ── */
  &:active {
    transform: translateY(0) scale(0.98);
    --btn-shadow: 0 1px 4px rgba(0, 113, 227, 0.20);
    transition-duration: 50ms;  /* 按下瞬间反馈 */
  }

  /* ── Focus-visible (键盘导航) ── */
  &:focus-visible {
    outline: none;
    box-shadow:
      0 0 0 2px var(--background),
      0 0 0 4px var(--brand-accent-ring),
      var(--btn-shadow);
  }

  /* ── Loading 态 ── */
  &[aria-busy="true"] {
    position: relative;
    color: transparent;
    pointer-events: none;
  }
  &[aria-busy="true"]::after {
    content: '';
    position: absolute;
    inset: calc(50% - 8px);
    width: 16px;
    height: 16px;
    border: 2px solid rgba(255,255,255,0.3);
    border-top-color: white;
    border-radius: 50%;
    animation: spin-slow 0.6s linear infinite;
  }

  /* ── Success 态 ── */
  &[aria-checked="true"] {
    --btn-bg: var(--success-500);
    animation: pulse-glow 0.6s var(--ease-apple-default) 1;
  }

  /* ── Disabled 态 ── */
  &:disabled {
    opacity: 0.45;
    pointer-events: none;
    filter: grayscale(30%);
  }
}

/* 次要按钮变体 */
.glass-btn-secondary {
  --btn-bg: transparent;
  --btn-text: var(--foreground);
  --btn-border: var(--border);
  --btn-shadow: none;

  &:hover {
    --btn-bg: color-mix(in oklch, var(--foreground), transparent 95%);
    --btn-border: color-mix(in oklch, var(--foreground), transparent 80%);
  }
}

/* 玻璃态按钮 (在玻璃卡片上的按钮) */
.glass-btn-ghost {
  --btn-bg: rgba(255, 255, 255, 0.10);
  --btn-text: var(--foreground);
  --btn-border: rgba(255, 255, 255, 0.12);
  --btn-shadow: none;
  backdrop-filter: blur(8px);

  &:hover {
    --btn-bg: rgba(255, 255, 255, 0.18);
    --btn-border: rgba(255, 255, 255, 0.20);
  }
}
```

#### 5.5.2 输入框聚焦动效

```css
/* components/_glass-input.css */

.glass-input-wrapper {
  position: relative;
  display: flex;
  align-items: center;
  border-radius: var(--radius-md);
  background: var(--s1-bg);
  backdrop-filter: var(--s1-blur);
  border: 1px solid var(--s1-border);
  transition:
    border-color var(--duration-quick),
    box-shadow var(--duration-quick);

  /* ── 聚焦光环 ── */
  &:focus-within {
    border-color: var(--brand-400);
    box-shadow:
      0 0 0 3px var(--brand-accent-ring),
      inset 0 1px 0 rgba(255, 255, 255, 0.06);
  }

  /* ── 校验错误态 ── */
  &[data-invalid="true"] {
    border-color: var(--danger-500);
    box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.15);
    animation: shake 0.4s var(--ease-apple-default);
  }

  /* ── 校验成功态 ── */
  &[data-valid="true"] {
    border-color: var(--success-500);
  }
}

/* 错误抖动动画 */
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  20% { transform: translateX(-4px); }
  40% { transform: translateX(4px); }
  60% { transform: translateX(-3px); }
  80% { transform: translateX(3px); }
}

/* 清除按钮出现动画 */
.glass-input-clear {
  opacity: 0;
  transform: scale(0.8);
  transition: all var(--duration-micro) var(--ease-spring-snappy);
}
.glass-input-wrapper:focus-within .glass-input-clear,
.glass-input-wrapper:hover .glass-input-clear {
  opacity: 1;
  transform: scale(1);
}
```

#### 5.5.3 微交互集合

```css
/* animations/_micro-interactions.css */

/* ── 点击涟漪 (纯 CSS，无 JS) ── */
.ripple {
  position: relative;
  overflow: hidden;
}
.ripple::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at center, rgba(255,255,255,0.3) 0%, transparent 70%);
  opacity: 0;
  transition: opacity 0.3s;
}
.ripple:active::after {
  opacity: 1;
  transition: opacity 0s;  /* 立即显示，渐隐由父级控制 */
}

/* ── Hover 上浮卡片 ── */
.card-lift {
  transition: transform var(--duration-quick) var(--ease-spring-snappy),
              box-shadow var(--duration-quick) var(--ease-apple-default);
}
.card-lift:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.10);
}

/* ── 图标微旋转 ── */
.icon-spin-hover {
  transition: transform var(--duration-quick) var(--ease-spring-snappy);
}
.icon-spin-hover:hover {
  transform: rotate(15deg) scale(1.1);
}

/* ── 链接下划线滑入 ── */
.link-underline {
  position: relative;
  text-decoration: none;
}
.link-underline::after {
  content: '';
  position: absolute;
  bottom: -2px;
  left: 0;
  width: 100%;
  height: 2px;
  background: var(--brand-500);
  border-radius: 2px;
  transform: scaleX(0);
  transform-origin: right;
  transition: transform var(--duration-quick) var(--ease-apple-default);
}
.link-underline:hover::after {
  transform: scaleX(1);
  transform-origin: left;
}

/* ── 复选框勾选动画 ── */
.checkbox-custom {
  appearance: none;
  width: 20px;
  height: 20px;
  border: 2px solid var(--border);
  border-radius: 6px;
  transition: all var(--duration-micro) var(--ease-spring-snappy);
  cursor: pointer;
  position: relative;
}
.checkbox-custom:checked {
  background: var(--brand-500);
  border-color: var(--brand-500);
  animation: checkbox-pop 0.2s var(--ease-spring-snappy);
}
.checkbox-custom:checked::after {
  content: '';
  position: absolute;
  left: 5px;
  top: 2px;
  width: 6px;
  height: 10px;
  border: solid white;
  border-width: 0 2px 2px 0;
  transform: rotate(45deg);
  animation: check-draw 0.15s 0.05s ease both;
}
@keyframes checkbox-pop {
  0% { transform: scale(1); }
  50% { transform: scale(1.15); }
  100% { transform: scale(1); }
}
@keyframes check-draw {
  from { clip-path: inset(0 100% 0 0); }
  to { clip-path: inset(0 0 0 0); }
}

/* ── Toggle 开关 ── */
.toggle-switch {
  --toggle-width: 44px;
  --toggle-height: 24px;
  --toggle-thumb: 18px;

  appearance: none;
  width: var(--toggle-width);
  height: var(--toggle-height);
  background: var(--neutral-300);
  border-radius: 9999px;
  position: relative;
  transition: background var(--duration-quick);
  cursor: pointer;
}
.toggle-switch::after {
  content: '';
  position: absolute;
  top: 3px;
  left: 3px;
  width: var(--toggle-thumb);
  height: var(--toggle-thumb);
  background: white;
  border-radius: 50%;
  box-shadow: 0 1px 3px rgba(0,0,0,0.15);
  transition: transform var(--duration-quick) var(--ease-spring-snappy);
}
.dark .toggle-switch::after {
  background: var(--neutral-100);
}
.toggle-switch:checked {
  background: var(--brand-500);
}
.toggle-switch:checked::after {
  transform: translateX(calc(var(--toggle-width) - var(--toggle-height)));
}
```

---

### 5.6 光影系统 — 阴影、光源、环境光

#### 5.6.1 多层阴影体系

告别扁平的 `box-shadow`，建立有纵深感的阴影层级：

```css
/* effects/_shadows.css */

:root {
  /* ═══ 阴影层级 token ═══ */
  --shadow-micro:  0 1px 2px rgba(0, 0, 0, 0.04);
  --shadow-near:   0 2px 8px rgba(0, 0, 0, 0.06);
  --shadow-mid:    0 4px 16px rgba(0, 0, 0, 0.08);
  --shadow-far:    0 8px 32px rgba(0, 0, 0, 0.10);
  --shadow-distant:0 16px 48px rgba(0, 0, 0, 0.14);

  /* ═══ 品牌光晕 ═══ */
  --glow-brand:    0 0 20px rgba(0, 113, 227, 0.15), 0 0 60px rgba(0, 113, 227, 0.05);
  --glow-success:  0 0 20px rgba(34, 197, 94, 0.15);
  --glow-danger:   0 0 20px rgba(239, 68, 68, 0.15);
}

/* 工具类 */
.shadow-micro    { box-shadow: var(--shadow-micro); }
.shadow-near     { box-shadow: var(--shadow-near); }
.shadow-mid      { box-shadow: var(--shadow-mid); }
.shadow-far      { box-shadow: var(--shadow-far); }
.shadow-distant  { box-shadow: var(--shadow-distant); }

/* 光晕效果 — 用于突出卡片 */
.glow-brand  { box-shadow: var(--shadow-mid), var(--glow-brand); }
.glow-success{ box-shadow: var(--shadow-near), var(--glow-success); }

/* 内阴影 — 嵌入感 */
.shadow-inset-top {
  box-shadow: inset 0 4px 12px -6px rgba(0, 0, 0, 0.08);
}
```

#### 5.6.2 环境光背景系统

```css
/* effects/_lighting.css */

/* ═══ 环境光球 (装饰性模糊光斑) ═══ */
.ambient-orb {
  position: fixed;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.4;
  pointer-events: none;
  z-index: -1;
}

.ambient-orb-top {
  width: 600px;
  height: 600px;
  top: -300px;
  right: -200px;
  background: radial-gradient(circle, rgba(0, 113, 227, 0.12), transparent);
  animation: orb-1 20s ease-in-out infinite;
}

.ambient-orb-bottom {
  width: 500px;
  height: 500px;
  bottom: -200px;
  left: -200px;
  background: radial-gradient(circle, rgba(100, 130, 200, 0.08), transparent);
  animation: orb-2 25s ease-in-out infinite;
}

.ambient-orb-accent {
  width: 400px;
  height: 400px;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  background: radial-gradient(circle, rgba(80, 160, 255, 0.06), transparent);
  animation: orb-3 22s ease-in-out infinite;
}

/* ═══ 页面顶部光源 (Light Ray) ═══ */
.light-ray {
  position: fixed;
  top: 0;
  left: 50%;
  transform: translateX(-50%);
  width: 800px;
  height: 400px;
  background: radial-gradient(
    ellipse 80% 60% at 50% 0%,
    rgba(0, 113, 227, 0.04),
    transparent
  );
  pointer-events: none;
  z-index: -1;
}

/* ═══ 卡片顶部高光线 ═══ */
.card-highlight {
  position: relative;
}
.card-highlight::before {
  content: '';
  position: absolute;
  top: 0;
  left: 8px;
  right: 8px;
  height: 1px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(255, 255, 255, 0.2),
    transparent
  );
  z-index: 1;
  pointer-events: none;
}
```

#### 5.6.3 渐变边框

```css
/* effects/_borders.css */

/* ═══ 渐变边框 (使用 mask 技术) ═══ */
.gradient-border {
  position: relative;
  border-radius: var(--radius-xl);
}
.gradient-border::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: 1px;
  background: linear-gradient(
    135deg,
    rgba(255, 255, 255, 0.20),
    rgba(255, 255, 255, 0.04),
    rgba(255, 255, 255, 0.12)
  );
  mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  mask-composite: exclude;
  -webkit-mask-composite: xor;
  pointer-events: none;
}

/* ═══ 发光边框 (动画) ═══ */
@property --border-angle {
  syntax: '<angle>';
  initial-value: 0deg;
  inherits: false;
}

.glow-border {
  --border-angle: 0deg;
  position: relative;
  border-radius: var(--radius-xl);
}
.glow-border::before {
  content: '';
  position: absolute;
  inset: -2px;
  border-radius: inherit;
  padding: 2px;
  background: conic-gradient(
    from var(--border-angle),
    transparent 0%,
    var(--brand-400) 10%,
    var(--brand-500) 50%,
    var(--brand-400) 90%,
    transparent 100%
  );
  mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  mask-composite: exclude;
  -webkit-mask-composite: xor;
  animation: border-rotate 3s linear infinite;
  pointer-events: none;
}
```

---

### 5.7 CSS 装饰元素 — 零图片素材的视觉丰富度

#### 5.7.1 几何装饰图案

```css
/* ═══ 网格点阵背景 ═══ */
.bg-dot-grid {
  background-image: radial-gradient(
    circle,
    color-mix(in oklch, var(--foreground), transparent 92%) 1px,
    transparent 1px
  );
  background-size: 24px 24px;
}

/* ═══ 对角线纹理 ═══ */
.bg-diagonal-stripes {
  background-image: repeating-linear-gradient(
    45deg,
    transparent,
    transparent 4px,
    color-mix(in oklch, var(--foreground), transparent 97%) 4px,
    color-mix(in oklch, var(--foreground), transparent 97%) 5px
  );
}

/* ═══ 径向光晕 ═══ */
.bg-radial-glow {
  background:
    radial-gradient(ellipse 80% 50% at 50% 0%, rgba(0, 113, 227, 0.06), transparent),
    radial-gradient(ellipse 60% 40% at 80% 100%, rgba(100, 130, 200, 0.04), transparent);
}
```

#### 5.7.2 装饰性分隔线

```css
/* ═══ 渐变分隔线 ═══ */
.divider-gradient {
  height: 1px;
  background: linear-gradient(
    90deg,
    transparent,
    var(--border),
    transparent
  );
  border: none;
}

/* ═══ 带图标的分隔线 ═══ */
.divider-ornament {
  display: flex;
  align-items: center;
  gap: 1rem;
  color: var(--muted-foreground);
}
.divider-ornament::before,
.divider-ornament::after {
  content: '';
  flex: 1;
  height: 1px;
  background: linear-gradient(
    90deg,
    transparent,
    var(--border),
    transparent
  );
}
```

---

### 5.8 排版系统升级

#### 5.8.1 可变字体与现代排版

```css
/* tokens/_typography.css */

:root {
  /* ═══ 字体族 ═══ */
  --font-sans: "SF Pro Display", "Inter Variable", "Inter", system-ui, sans-serif;
  --font-mono: "SF Mono", "JetBrains Mono", "Fira Code", ui-monospace, monospace;
  --font-display: "SF Pro Display", "Inter Variable", system-ui, sans-serif;

  /* ═══ 字号阶梯 (Major Third 1.25 比例) ═══ */
  --text-xs:   0.75rem;    /* 12px */
  --text-sm:   0.875rem;   /* 14px */
  --text-base: 1rem;       /* 16px */
  --text-lg:   1.125rem;   /* 18px */
  --text-xl:   1.25rem;    /* 20px */
  --text-2xl:  1.5rem;     /* 24px */
  --text-3xl:  1.875rem;   /* 30px */
  --text-4xl:  2.25rem;    /* 36px */
  --text-5xl:  3rem;       /* 48px */

  /* ═══ 行高 ═══ */
  --leading-tight:   1.2;   /* 标题 */
  --leading-snug:    1.375;
  --leading-normal:  1.5;   /* 正文 */
  --leading-relaxed: 1.625;

  /* ═══ 字重 (Inter 可变字体映射) ═══ */
  --weight-light:    300;
  --weight-regular:  400;
  --weight-medium:   500;
  --weight-semibold: 600;
  --weight-bold:     700;

  /* ═══ 字间距 ═══ */
  --tracking-tight:  -0.02em;  /* 大标题 */
  --tracking-normal:  0;
  --tracking-wide:    0.02em;  /* 全大写标签 */
}
```

#### 5.8.2 CSS 文本效果

```css
/* ═══ 渐变文字 ═══ */
.text-gradient {
  background: linear-gradient(135deg, var(--brand-400), var(--brand-600));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

/* ═══ 文字光晕 ═══ */
.text-glow {
  text-shadow: 0 0 20px rgba(0, 113, 227, 0.3);
}

/* ═══ 平衡换行 (headline 专用) ═══ */
.text-balance {
  text-wrap: balance;
}

/* ═══ 数字等宽显示 ═══ */
.tabular-nums {
  font-variant-numeric: tabular-nums;
}
```

---

### 5.9 响应式升级 — Container Queries + 高级 Grid

#### 5.9.1 容器查询

告别仅依赖视口宽度的 `@media`，引入组件级响应式：

```css
/* layouts/_container-queries.css */

/* 定义容器 */
.dashboard-grid {
  container-type: inline-size;
  container-name: dashboard;
}

.stats-row {
  container-type: inline-size;
  container-name: stats;
}

/* ═══ 基于容器宽度的响应 ═══ */
@container dashboard (min-width: 900px) {
  .kpi-card {
    grid-column: span 1;
  }
}
@container dashboard (max-width: 600px) {
  .kpi-card {
    grid-column: span 2;
    padding: 1rem;
  }
}

@container stats (max-width: 400px) {
  .stat-value {
    font-size: var(--text-2xl);
  }
  .stat-label {
    display: none;
  }
}
```

#### 5.9.2 CSS Grid 高级布局

```css
/* layouts/_grid-dashboard.css */

.dashboard-layout {
  display: grid;
  grid-template-columns:
    [full-start] 1fr
    [content-start] minmax(0, 1200px) [content-end]
    1fr [full-end];
  gap: 1.5rem;
}

/* 全宽元素 */
.dashboard-layout > .full-bleed {
  grid-column: full;
}

/* 内容宽度元素 */
.dashboard-layout > * {
  grid-column: content;
}

/* KPI 卡片自适应网格 */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(240px, 100%), 1fr));
  gap: 1rem;
}

/* 图表区双列布局 */
.charts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(400px, 100%), 1fr));
  gap: 1.5rem;
}
```

---

### 5.10 自定义表单元素美化

```css
/* ═══ Range 滑块 ═══ */
input[type="range"] {
  appearance: none;
  height: 6px;
  border-radius: 3px;
  background: var(--neutral-200);
  cursor: pointer;
}
input[type="range"]::-webkit-slider-thumb {
  appearance: none;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--brand-500);
  border: 2px solid white;
  box-shadow: var(--shadow-near);
  transition: transform var(--duration-micro) var(--ease-spring-snappy);
}
input[type="range"]::-webkit-slider-thumb:hover {
  transform: scale(1.15);
}
input[type="range"]::-webkit-slider-thumb:active {
  transform: scale(0.95);
}

/* ═══ Progress 进度条 ═══ */
progress {
  appearance: none;
  height: 8px;
  border-radius: 4px;
  overflow: hidden;
}
progress::-webkit-progress-bar {
  background: var(--neutral-200);
  border-radius: 4px;
}
progress::-webkit-progress-value {
  background: linear-gradient(90deg, var(--brand-400), var(--brand-500));
  border-radius: 4px;
  transition: width 0.3s var(--ease-apple-default);
}

/* ═══ Select 下拉美化 ═══ */
select.glass-select {
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath d='M3 5l3 3 3-3' fill='none' stroke='%23666' stroke-width='1.5' stroke-linecap='round'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 12px center;
  padding-right: 36px;
}
```

---

### 5.11 空状态 CSS 插画系统

不依赖图片/SVG 文件，用纯 CSS 绘制空状态插画：

```css
/* components/_empty-state.css */

.empty-illustration {
  width: 120px;
  height: 120px;
  margin: 0 auto 1.5rem;
  position: relative;
  opacity: 0.6;
}

/* ═══ 空数据：柱状图占位 ═══ */
.empty-chart {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 8px;
  height: 100%;
}
.empty-chart .bar {
  width: 16px;
  border-radius: 4px;
  background: var(--neutral-200);
  animation: breathe 2s ease-in-out infinite;
}
.empty-chart .bar:nth-child(1) { height: 30%; animation-delay: 0s; }
.empty-chart .bar:nth-child(2) { height: 50%; animation-delay: 0.2s; }
.empty-chart .bar:nth-child(3) { height: 40%; animation-delay: 0.4s; }
.empty-chart .bar:nth-child(4) { height: 60%; animation-delay: 0.6s; }
.empty-chart .bar:nth-child(5) { height: 35%; animation-delay: 0.8s; }

/* ═══ 空搜索：放大镜 + 圆圈 ═══ */
.empty-search {
  display: flex;
  align-items: center;
  justify-content: center;
}
.empty-search::before {
  content: '';
  width: 60px;
  height: 60px;
  border-radius: 50%;
  border: 3px solid var(--neutral-300);
  position: relative;
}
.empty-search::after {
  content: '';
  width: 3px;
  height: 20px;
  background: var(--neutral-300);
  border-radius: 2px;
  transform: rotate(-45deg) translate(22px, 22px);
  position: absolute;
}
```

---

### 5.12 暗色模式深度优化

```css
/* themes/_dark.css */

.dark {
  /* ═══ 暗色模式特殊处理 ═══ */

  /* 图片/图表在暗色下降低亮度 */
  img, svg, canvas {
    filter: brightness(0.9) contrast(1.05);
  }

  /* 代码块暗色主题 */
  pre, code {
    background: oklch(0.18 0 0);
    color: oklch(0.85 0 0);
    border: 1px solid oklch(0.25 0 0);
  }

  /* 暗色表格行悬停 */
  tr:hover td {
    background: rgba(255, 255, 255, 0.03);
  }

  /* 暗色模式玻璃态微调 — 更明显的边框 */
  .glass-surface {
    border-color: rgba(255, 255, 255, 0.08);
  }

  /* 暗色输入框 placeholder 更亮 */
  ::placeholder {
    color: oklch(0.60 0 0);
  }
}
```

---

### 5.13 打印样式

```css
/* base/_print.css */

@media print {
  /* 隐藏交互元素 */
  .sidebar, .glass-btn, .toast-container, nav,
  [role="navigation"], [role="toolbar"] {
    display: none !important;
  }

  /* 全宽内容 */
  .main-content {
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
  }

  /* 移除玻璃效果 (打印不需要) */
  .glass-surface, .glass-surface-2, .glass-surface-3 {
    background: white !important;
    backdrop-filter: none !important;
    box-shadow: none !important;
    border: 1px solid #e5e5e5 !important;
  }

  /* 确保文字可读 */
  body {
    color: black !important;
    background: white !important;
    font-size: 12pt;
  }

  /* 链接显示 URL */
  a[href]::after {
    content: " (" attr(href) ")";
    font-size: 0.8em;
    color: #666;
  }

  /* 分页控制 */
  .page-break-before { page-break-before: always; }
  .page-break-after  { page-break-after: always; }
  h2, h3 { page-break-after: avoid; }
  table { page-break-inside: avoid; }
}
```

---

### 5.14 动效降级与性能

```css
/* utilities/_reduced-motion.css */

/* ═══ 尊重用户动效偏好 ═══ */
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }

  .ambient-orb { display: none; }
  .glass-sheen::after { display: none; }
  .glow-border::before { display: none; }
}

/* ═══ 性能预算 ═══ */
/* GPU 加速 (仅对需要动画的元素) */
.gpu-accelerated {
  transform: translateZ(0);
  will-change: transform;
}

/* 限制重绘范围 */
.contain-paint {
  contain: paint;
}
.contain-layout {
  contain: layout style;
}

/* 内容可见性 (长列表虚拟化辅助) */
.content-visibility-auto {
  content-visibility: auto;
  contain-intrinsic-size: 0 500px;
}
```

---

### 5.15 CSS 美化工程交付清单

#### Phase 2A：CSS 基础设施（Week 5-6）

- [ ] CSS 架构重组：7 层 @layer + 46 个模块文件
- [ ] `tokens/` 目录：7 个 Token 文件全部变量定义
- [ ] `themes/` 目录：亮/暗/高对比度/色盲 4 套主题
- [ ] 完整 OKLCH 色板（25 语义色 × 2 主题 + 10 图表色）
- [ ] 5 层玻璃态标高 (S0-S4) + 噪点纹理系统
- [ ] 多层阴影 (5 级) + 光晕效果
- [ ] 渐变边框 (gradient-border / glow-border)
- [ ] 环境光球系统 (3 个装饰光球)

#### Phase 2B：动效与微交互（Week 6-7）

- [ ] `animations/` 目录：25+ @keyframes 注册表
- [ ] CSS 缓动函数库 (6 条自定义 cubic-bezier)
- [ ] 过渡工具类 (fade/scale/slide 预设)
- [ ] 微交互库 (button 状态机 / ripple / card-lift / link-underline / checkbox / toggle)
- [ ] 滚动驱动动画 (scroll-reveal / parallax / reading-progress)
- [ ] View Transitions API 页面过渡
- [ ] 骨架屏 shimmer + 金属光泽效果

#### Phase 2C：组件样式与装饰（Week 7-8）

- [ ] `components/` 目录：16 个组件专属样式表
- [ ] GlassButton 完整状态机 (idle/hover/active/loading/success/disabled)
- [ ] GlassInput 聚焦光环 + 校验动画 + 清除按钮
- [ ] 自定义表单控件美化 (range / progress / select / checkbox / toggle)
- [ ] 数据表格增强 (排序指示器 / 固定列 / 行选择高亮)
- [ ] Toast 出入动画 + 类型指示图标
- [ ] 空状态 CSS 插画 (chart / search / folder / error 4 套)

#### Phase 2D：布局与响应式（Week 8）

- [ ] CSS Grid 仪表盘布局 (full-bleed + content + KPI 自适应网格)
- [ ] Container Queries 组件级响应式
- [ ] 暗色模式深度优化 (图片降亮 / 代码块 / 表格 / placeholder)
- [ ] 打印样式完整 (隐藏交互 / 去玻璃效果 / URL 显示 / 分页)
- [ ] `prefers-reduced-motion` 全局降级
- [ ] 性能优化 (GPU 加速 / contain / content-visibility)

---

### 5.16 动效体系 — Framer Motion 补充层

> CSS 覆盖 90% 动效场景后，Framer Motion 仅用于复杂编排。

| 场景 | 纯 CSS | Framer Motion |
|------|--------|---------------|
| hover/press 微交互 | ✅ CSS transition | — |
| 页面入场/退场 | ✅ View Transitions API | ✅ AnimatePresence (Safari 降级) |
| 列表交错编排 | ✅ CSS stagger + animation-delay | ✅ staggerChildren (动态数量) |
| 数字滚动 | — | ✅ useSpring + useTransform |
| 手势跟随 (拖拽) | — | ✅ drag / useDrag |
| 布局动画 (FLIP) | — | ✅ layoutId / AnimateLayout |
| 视差滚动 | ✅ scroll-driven animation | ✅ useScroll (更精确) |
| 条件动画编排 | — | ✅ useAnimate / animation controls |

---

### 5.17 数据可视化升级

#### 5.17.1 图表 CSS 容器样式

```css
/* components/_charts.css */

.chart-container {
  container-type: inline-size;
  container-name: chart;
  background: var(--s1-bg);
  backdrop-filter: var(--s1-blur);
  border: 1px solid var(--s1-border);
  border-radius: var(--radius-xl);
  padding: 1.5rem;
  box-shadow: var(--shadow-near);
}

/* Recharts 自定义 Tooltip 玻璃态 */
.recharts-tooltip-wrapper .custom-tooltip {
  background: var(--s3-bg) !important;
  backdrop-filter: var(--s3-blur) !important;
  border: 1px solid var(--s3-border) !important;
  border-radius: var(--radius-md) !important;
  box-shadow: var(--shadow-far) !important;
  padding: 0.75rem 1rem !important;
}

/* 图表响应式 */
@container chart (max-width: 400px) {
  .recharts-legend-wrapper { display: none; }
  .recharts-cartesian-axis-tick-value { font-size: 10px; }
}

/* 图表加载骨架 */
.chart-skeleton {
  width: 100%;
  height: 300px;
  background: linear-gradient(
    105deg,
    var(--neutral-200) 0%,
    var(--neutral-100) 40%,
    var(--neutral-200) 80%
  );
  background-size: 200% 100%;
  animation: shimmer 2s ease-in-out infinite;
  border-radius: var(--radius-lg);
}
```

#### 5.17.2 图表类型扩展

| 新增图表 | 应用页面 | 交互特性 |
|---------|---------|---------|
| 堆叠面积图 | Analytics 成本归因 | 点击图例切换系列 |
| 热力图 | Analytics 时段分析 | hover 显示时段明细 |
| 雷达图 | Optimization 规则覆盖 | 多维度对比 |
| 桑基图 | Root Cause 流向 | D3.js 集成（特例） |
| 瀑布图 | Budgets 月度变化 | 增减一目了然 |
| 仪表盘 | Overview KPI | 实时数据驱动 |
| 散点图 | Sessions 时长 vs Token | 异常值高亮 |
| 柱线混合图 | Forecast 预测 vs 实际 | 双 Y 轴 |

#### 5.17.3 图表交互增强

- **Crosshair 联动**: 多图表共享同一时间轴，hover 联动高亮
- **Brush 刷选**: 时间序列图表支持拖拽选择时间范围
- **Zoom 缩放**: 滚轮缩放 + 双击重置
- **导出**: 图表 → PNG/SVG 下载按钮

---

### 5.18 用户体验流程优化

#### 5.18.1 导航与信息架构

| 改进项 | 当前 | v2.0 |
|--------|------|------|
| 侧边栏分组 | 平铺 17 项 | 分组折叠（概览 / 成本分析 / 优化 / 系统）+ 搜索 |
| 面包屑 | 基础路径 | + 动态上下文（项目名、会话 ID） |
| 快捷键 | 无 | 全局快捷键体系（Ctrl+K 搜索、Ctrl+B 侧边栏） |
| 最近访问 | 无 | 侧边栏「最近」分组（localStorage） |
| 收藏页面 | 无 | 页面收藏钉选 |

#### 5.18.2 数据输入体验

| 改进项 | 当前 | v2.0 |
|--------|------|------|
| 表单验证 | 手动 useState | React Hook Form + Zod Schema |
| 自动保存 | 无 | 设置页编辑后 3s 自动保存 |
| 草稿恢复 | 无 | 表单草稿 localStorage 暂存 |
| 批量操作 | 无 | 列表批量选择 + 批量删除/导出 |
| 撤销操作 | 无 | Toast 内「撤销」按钮（5s 窗口） |

#### 5.18.3 反馈与状态沟通

| 场景 | 当前 | v2.0 |
|------|------|------|
| 加载中 | 骨架屏 / Spin | 骨架屏 + 渐进加载（先显示缓存再更新） |
| 空状态 | 统一 EmptyState | 按页面定制的 CSS 空状态插画 + 引导操作 |
| 错误状态 | ErrorState + 重试 | + 错误分类（网络/权限/服务端）+ 对应操作 |
| 成功操作 | Toast 提示 | + 关联操作（「查看详情」「撤销」） |
| 长时间操作 | 无进度 | 进度条 + 预估剩余时间 |

#### 5.18.4 交付清单

- [ ] 侧边栏搜索 + 分组折叠
- [ ] 全局快捷键体系（Ctrl+K / Ctrl+B / ?）
- [ ] React Hook Form + Zod 表单重构
- [ ] 自动保存 + 草稿恢复
- [ ] 批量操作（列表选择 + 批量动作）
- [ ] 按页面定制的空状态 (CSS 插画 4 套)
- [ ] 长时间操作进度指示

---

### 5.19 无障碍（Accessibility）升级

#### 5.19.1 升级方案（WCAG 2.1 AA 目标）

| 类别 | 改进项 |
|------|--------|
| 键盘导航 | Tab 顺序合理 · 焦点可见指示器 · 跳过导航链接 · 快捷键不冲突 |
| 屏幕阅读器 | aria-label · aria-describedby · role · 动态内容 aria-live |
| 色彩 | 对比度 ≥4.5:1（正文）· ≥3:1（大文本）· 色盲友好图表 |
| 表单 | label 关联 · error 描述 · 必填指示 · 聚焦自动滚动 |
| 动效 | prefers-reduced-motion 全局响应 · 无闪烁内容 |
| 缩放 | 200% 缩放不丢失内容 · 响应式布局支持 |

#### 5.19.2 交付清单

- [ ] axe-core / Lighthouse 审计 0 严重问题
- [ ] 键盘导航全面测试通过
- [ ] 屏幕阅读器标签完整
- [ ] `prefers-reduced-motion` 适配
- [ ] `prefers-contrast: high` 高对比度主题
- [ ] `prefers-color-scheme` 自动主题跟随

---

### 5.20 国际化（i18n）扩展

| 改进项 | 当前 | v2.0 |
|--------|------|------|
| 语言数量 | 2 (en/zh) | 3 (+ja 日语) |
| 翻译覆盖率 | ~300 keys | 450+ keys |
| 缺失检测 | 无 | CI 自动检测未翻译 key |
| 日期/数字 | 基础 locale | Intl 完整适配（日期格式、货币、数字分隔） |
| 语言切换 | 手动点击 | + 自动检测浏览器语言 + URL 参数 |
| CSS 逻辑属性 | 无 | 全面使用 `margin-inline`/`padding-inline` 等逻辑属性支持 RTL |

---

## 6. 板块 B：后端升级计划

### 6.1 数据库升级 — SQLite → PostgreSQL

#### 6.1.1 背景与动机

SQLite 在 v1.0 开发阶段提供了零配置的便利，但在生产环境中存在以下限制：
- **并发写入瓶颈** — SQLite 单写者模型，WAL 模式仅缓解不可解决
- **连接池受限** — 多实例部署时数据一致性问题
- **类型系统弱** — 缺少 PostgreSQL 的 JSONB、数组、全文搜索等高级类型
- **运维成熟度** — 缺少主从复制、时间点恢复、连接池中间件

#### 6.1.2 迁移方案

**阶段 1：Alembic 迁移脚本（Week 1-2）**

```bash
# 初始化 Alembic
alembic init -t async alembic/

# 生成初始迁移（从 ORM 模型）
alembic revision --autogenerate -m "v2_initial_postgresql_schema"

# 迁移策略
alembic/
├── versions/
│   ├── 001_initial_schema.py      # 21 个 ORM 模型的初始 DDL
│   ├── 002_seed_data.py           # 8 条种子规则 + 初始管理员
│   ├── 003_indexes.py             # 性能索引
│   └── 004_constraints.py         # 外键 + 检查约束
├── env.py                         # 异步环境配置
└── script.py.mako                 # 迁移模板
```

**阶段 2：数据迁移工具（Week 2-3）**

```python
# scripts/migrate_sqlite_to_pg.py
class DataMigrator:
    """SQLite → PostgreSQL 数据迁移器"""
    
    async def migrate(self):
        # 1. 读取 SQLite 所有表数据
        # 2. 转换数据类型（SQLite 弱类型 → PG 强类型）
        # 3. 按外键依赖顺序写入 PostgreSQL
        # 4. 逐表校验行数一致性
        # 5. 抽样校验数据内容
```

**阶段 3：双写过渡（Week 3-4）**

- 配置 `DATABASE_URL` 环境变量切换后端
- 支持 `DB_BACKEND=sqlite|postgresql` 运行时选择
- SQL 翻译层（`?` → `$1`）保留作为兼容垫片
- PostgreSQL 连接池配置（min=5, max=20, overflow=10）

#### 6.1.3 交付清单

- [ ] Alembic 初始化 + 4 个迁移脚本
- [ ] SQLite → PG 数据迁移工具
- [ ] 迁移前后行数校验通过
- [ ] `Database` 类 PostgreSQL 适配
- [ ] 连接池配置优化
- [ ] docker-compose 添加 PostgreSQL 服务
- [ ] 迁移文档（`docs/guides/database-migration.md`）

---

### 6.2 缓存层升级 — Redis L2 完整实现

#### 6.2.1 当前问题
- L1 内存缓存可用，L2 Redis 配置存在但未完整测试
- 缓存策略不统一（部分模块有缓存，部分没有）
- 缺少缓存失效策略和缓存键命名规范

#### 6.2.2 升级方案

**A. 缓存策略矩阵**

| 数据类型 | 缓存层级 | TTL | 失效策略 |
|---------|---------|-----|---------|
| 用户会话/JWT | L2 Redis | 与 Token 同生命周期 | 登出时主动删除 |
| API 响应（Overview） | L1 + L2 | 60s L1 / 300s L2 | TTL 自动过期 |
| 定价配置 | L1 | 3600s | 配置文件变更时删除 |
| 分析结果（cost trend） | L2 | 600s | 新数据写入时按 tag 批量失效 |
| 模型列表 | L1 + L2 | 3600s | 配置热重载时删除 |
| 速率限制计数器 | L2 Redis | 窗口周期 | TTL 自动过期 |
| 幂等键 | L2 Redis | 24h | TTL 自动过期 |
| 组织成员列表 | L2 | 300s | 成员变更时删除 |

**B. 缓存键命名规范**

```
{namespace}:{entity}:{identifier}[:{sub}]

示例：
  cost:overview:daily:2026-06-23
  auth:blacklist:jti:abc123
  org:12:members
  rate:login:192.168.1.1
  idem:550e8400-e29b-41d4-a716-446655440000
```

**C. 缓存预热与监控**

- 应用启动时预热热点数据（定价、模型列表）
- Prometheus 指标：命中率、未命中率、延迟、内存占用
- 缓存雪崩保护：TTL 随机偏移 ±10%

#### 6.2.3 交付清单

- [ ] Redis 连接池 + 哨兵模式支持
- [ ] 缓存策略矩阵全部实现
- [ ] 缓存键命名规范落地
- [ ] L2 缓存集成测试（含 Redis 实例）
- [ ] 缓存监控仪表盘

---

### 6.3 API 层升级

#### 6.3.1 API 版本化

**问题**: 当前所有端点统一挂载 `/api/v1`，无 v2 规划。

**方案**:

```python
# src/api/__init__.py
def create_app():
    app = FastAPI()
    
    # v1（稳定，向后兼容）
    v1 = FastAPI(version="1.0.0", lifespan=v1_lifespan)
    register_v1_routers(v1)
    app.mount("/api/v1", v1)
    
    # v2（新功能，渐进迁移）
    v2 = FastAPI(version="2.0.0", lifespan=v2_lifespan)
    register_v2_routers(v2)
    app.mount("/api/v2", v2)
```

**v2 端点改进**:

| 改进 | v1 | v2 |
|------|----|----|
| 响应格式 | `{code, message, detail}` | + `meta: {page, total, version}` |
| 分页 | `page + page_size` Query | + cursor-based 游标分页 |
| 过滤 | 各端点独立 | 统一 `?filter[field]=value` 语法 |
| 排序 | 各端点独立 | 统一 `?sort=-created_at` 语法 |
| 字段选择 | 无 | `?fields=id,name,status` 稀疏字段集 |
| 批量操作 | 无 | `POST /api/v2/budgets/batch` 批量端点 |
| HATEOAS | 无 | 响应包含 `_links` 导航 |

#### 6.3.2 WebSocket 实时推送

**当前**: 纯 HTTP 请求-响应，无实时能力。

**新增 WebSocket 端点**:

| 端点 | 用途 | 推送事件 |
|------|------|---------|
| `WS /ws/overview` | 概览实时更新 | KPI 变化、新会话通知 |
| `WS /ws/alerts` | 告警实时推送 | 预算阈值告警、异常检测告警 |
| `WS /ws/agent` | Agent 执行进度 | 分析阶段、执行步骤、完成通知 |
| `WS /ws/chat` | 聊天流式 | 已有 SSE，增量增加 WS 支持 |

```python
# src/api/websocket.py
class WebSocketManager:
    """WebSocket 连接管理器"""
    def __init__(self):
        self.active_connections: dict[str, set[WebSocket]] = {}
    
    async def broadcast(self, channel: str, event: dict):
        """向频道所有连接广播事件"""
    
    async def send_personal(self, user_id: str, event: dict):
        """向特定用户发送事件"""
```

#### 6.3.3 交付清单

- [ ] `/api/v2` 挂载 + v1 保持兼容
- [ ] 统一过滤/排序/字段选择语法
- [ ] 游标分页支持
- [ ] HATEOAS `_links` 导航
- [ ] WebSocket 4 个端点
- [ ] WebSocket 认证（JWT token 通过 query param）
- [ ] 连接心跳 + 自动重连

---

### 6.4 安全加固

#### 6.4.1 安全升级清单

| 类别 | 改进项 | 优先级 |
|------|--------|--------|
| 认证 | JWT kid 轮换自动化 | **P0** |
| 认证 | 刷新令牌轮转（Refresh Token Rotation） | **P0** |
| 授权 | RBAC 粒度细化（项目级权限） | **P1** |
| 输入 | SQL 注入防护审计（规则 SQL 编辑器的 SELECT-only 加强） | **P0** |
| 输入 | XSS 防护（响应 Content-Type + CSP Header） | **P1** |
| 传输 | HTTPS 强制 + HSTS Header | **P0** |
| 存储 | 敏感字段数据库加密（API Key 已在日志脱敏，数据库也加密） | **P1** |
| 审计 | 审计日志完整性（覆盖所有写操作） | **P1** |
| 限流 | 端点级限流完善（当前仅 auth 端点） | **P1** |
| 依赖 | 依赖漏洞扫描（Safety / Dependabot） | **P1** |
| Header | Security Headers（CSP, X-Frame-Options, X-Content-Type-Options） | **P1** |

#### 6.4.2 安全 Headers 中间件

```python
# 新增中间件
@app.middleware("http")
async def security_headers_middleware(request, call_next):
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'"
    response.headers["X-XSS-Protection"] = "0"  # 由 CSP 替代
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response
```

#### 6.4.3 交付清单

- [ ] JWT kid 自动轮换
- [ ] Refresh Token Rotation
- [ ] 项目级 RBAC 权限
- [ ] 安全 Headers 中间件
- [ ] 审计日志覆盖所有写操作
- [ ] 端点级限流全面覆盖
- [ ] 依赖漏洞扫描加入 CI
- [ ] 渗透测试报告（OWASP Top 10）

---

### 6.5 性能优化

#### 6.5.1 查询优化

| 问题 | 优化方案 |
|------|---------|
| 会话列表 N+1 | JOIN 预加载关联数据 |
| 聚合查询慢 | 物化视图 + 定时刷新（PostgreSQL） |
| 分析查询全表扫 | 索引覆盖 + 分区裁剪 |
| 大数据集分页 | keyset/cursor 分页替代 offset |
| 重复查询 | L1+L2 缓存 |

#### 6.5.2 异步化

- 分析引擎执行 → 后台任务队列（APScheduler → Celery/ARQ 评估）
- 报告生成 → 异步生成 + 完成后通知
- 数据导出 → 异步导出 + 下载链接

#### 6.5.3 交付清单

- [ ] 慢查询日志分析 + Top 10 优化
- [ ] 数据库索引审计 + 缺失索引补充
- [ ] 物化视图（日聚合、月聚合）
- [ ] 异步任务队列（报告生成、分析执行）
- [ ] API P95 延迟 <200ms 压测验证

---

### 6.6 商业化完善

| 模块 | 当前状态 | v2.0 目标 |
|------|---------|-----------|
| 订阅计划 | CRUD 骨架 | 完整 Free/Pro/Enterprise 计划 + 特性矩阵 |
| License Key | CRUD 骨架 | RS256 签名验证 + 过期/吊销检查 |
| 用量计量 | 无 | Token / Session / API Call 三层计量 |
| 账单 | 无 | 月度账单生成 + 明细下载 |
| 支付集成 | 无 | Stripe/Paddle 集成（自部署可跳过） |
| 试用管理 | 无 | 14 天免费试用 + 到期提醒 |
| 升级引导 | 无 | 用量达到 80% 时引导升级 |

---

## 7. 板块 C：基础设施升级计划

### 7.1 Docker 生产化

#### 7.1.1 当前状态
- `docker-compose.yml` 可用（api + dashboard + analyzer + nginx）
- 缺少多环境配置（dev / staging / prod）
- 缺少健康检查细化
- 缺少资源限制配置

#### 7.1.2 升级方案

```yaml
# docker-compose.prod.yml（生产级）
services:
  postgres:
    image: postgres:16-alpine
    volumes: [pg_data:/var/lib/postgresql/data]
    healthcheck: { test: "pg_isready -U costcontrol", interval: 10s }
    deploy:
      resources:
        limits: { cpus: '2', memory: 2G }
        reservations: { cpus: '1', memory: 512M }

  redis:
    image: redis:7-alpine
    volumes: [redis_data:/data]
    healthcheck: { test: "redis-cli ping", interval: 10s }

  api:
    build: .
    depends_on: { postgres: healthy, redis: healthy }
    healthcheck: { test: "curl -f http://localhost:8000/health", interval: 15s }
    deploy:
      replicas: 2
      resources:
        limits: { cpus: '1', memory: 1G }
    environment:
      - DATABASE_URL=postgresql+asyncpg://...
      - REDIS_URL=redis://redis:6379/0

  nginx:
    image: nginx:alpine
    volumes: [./nginx.conf:/etc/nginx/nginx.conf]
    ports: ["80:80", "443:443"]
    depends_on: [api, frontend]

  prometheus:
    image: prom/prometheus
    volumes: [./config/prometheus.yml:/etc/prometheus/prometheus.yml]

  grafana:
    image: grafana/grafana
    volumes: [./config/grafana/dashboards:/etc/grafana/provisioning/dashboards]
```

#### 7.1.3 交付清单

- [ ] `docker-compose.prod.yml` 生产编排
- [ ] 多环境配置（`.env.dev` / `.env.staging` / `.env.prod`）
- [ ] 健康检查完善（含依赖检查）
- [ ] 资源限制配置
- [ ] 容器启动顺序控制（depends_on + healthcheck）

---

### 7.2 CI/CD 完善

#### 7.2.1 当前状态
- GitHub Actions CI 基础配置（lint + test）
- 缺少自动部署流水线

#### 7.2.2 升级方案

```yaml
# .github/workflows/ci.yml 升级
jobs:
  lint:
    - ruff check
    - mypy src/
    - eslint frontend/src/

  test:
    - pytest (matrix: py3.12, py3.13) + coverage
    - vitest (frontend unit)
    - playwright (E2E)

  security:
    - safety check (依赖漏洞)
    - bandit (代码安全扫描)
    - trivy (容器镜像扫描)

  build:
    needs: [lint, test, security]
    - docker build + push (multi-arch: amd64, arm64)

  deploy-staging:
    needs: build
    if: github.ref == 'refs/heads/develop'
    - deploy to staging server

  deploy-prod:
    needs: build
    if: github.ref == 'refs/heads/master'
    - deploy to production (manual approval)
```

#### 7.2.3 交付清单

- [ ] CI 流水线：lint → test → security → build → deploy
- [ ] 多架构 Docker 镜像（amd64 + arm64）
- [ ] Staging 自动部署
- [ ] Production 部署需人工审批
- [ ] 部署后自动冒烟测试

---

### 7.3 可观测性完善

| 组件 | 当前状态 | v2.0 目标 |
|------|---------|-----------|
| Prometheus | HTTP 指标 + 业务指标 | + Node Exporter + PG Exporter + Redis Exporter |
| Grafana | 配置存在，未生产验证 | 预置 5 个仪表盘（API / DB / 业务 / 系统 / 安全） |
| Sentry | 前端 + 后端已集成 | + 告警规则 + 错误分组优化 |
| 日志 | 结构化 JSON + 文件轮转 | + Loki 聚合 + Grafana 日志查询 |
| 告警 | Slack/Email 基础 | + Prometheus AlertManager + 值班轮转 |
| Uptime | 无 | Healthcheck 端点监控 |

---

### 7.4 灾备与数据管理

| 项目 | 方案 |
|------|------|
| 数据库备份 | PG 自动备份（pg_dump + WAL 归档）+ 保留 30 天 |
| 灾难恢复 | 恢复演练脚本 + RPO <1h / RTO <4h |
| 数据保留 | 会话数据保留 90 天，聚合数据保留 2 年 |
| 日志保留 | 应用日志 30 天，审计日志 1 年 |

---

## 8. 板块 D：质量保障升级计划

### 8.1 测试金字塔完善

```
当前测试金字塔                v2.0 目标测试金字塔
                                      
      ┌─────┐                   ┌─────────┐
      │ E2E │ 1 个              │   E2E   │ 20+ 个
      ├─────┤                   ├─────────┤
      │集成  │ 288 个           │  集成    │ 350+ 个
      ├─────┤                   ├─────────┤
      │单元  │ 777 个           │  单元    │ 900+ 个
      └─────┘                   └─────────┘
      后端 1310                   后端 1300+
                                      
      ┌─────┐                   ┌─────────┐
      │ E2E │ 1 个              │   E2E   │ 10+ 个
      ├─────┤                   ├─────────┤
      │组件  │ ~30 个            │  集成   │ 40+ 个
      ├─────┤                   ├─────────┤
      │单元  │ ~30 个            │  单元   │ 80+ 个
      └─────┘                   └─────────┘
      前端 ~60                    前端 130+
```

### 8.2 新增测试类型

| 测试类型 | 工具 | 覆盖目标 |
|---------|------|---------|
| E2E（后端+前端） | Playwright | 10 条关键用户旅程 |
| 安全测试 | Bandit + Safety + OWASP ZAP | 0 高危漏洞 |
| 性能测试 | Locust (升级) | 500 并发用户 |
| 无障碍测试 | axe-core + pa11y | WCAG 2.1 AA |
| 视觉回归测试 | Percy / Chromatic | 关键页面 |
| 迁移测试 | pytest + 临时 PG | 迁移脚本可重复执行 |
| 契约测试 | Schemathesis（已有，扩展） | 所有 v2 端点 |

### 8.3 测试基础设施

- [ ] 测试数据库：使用 PostgreSQL 测试容器（testcontainers-python）
- [ ] Redis 测试：使用 Redis 测试容器
- [ ] 测试数据工厂：Factory 模式（factory_boy）
- [ ] 测试报告：JUnit XML + Coverage XML + HTML Report
- [ ] CI 质量门禁：覆盖率 <85% 阻断合并

---

## 9. 阶段化路线图

### 9.1 六阶段升级路线

```
Phase 1: 基石        Phase 2: 数据        Phase 3: 体验
(Week 1-4)           (Week 5-8)           (Week 9-12)
PostgreSQL + Redis   前端设计系统 v2       API v2 + WebSocket
+ 安全加固           + 动效体系           + 商业化完善
+ CI/CD 完善         + 数据可视化升级     + 国际化扩展
                     + 用户体验优化       + 无障碍升级
                     
Phase 4: 运维        Phase 5: 质量        Phase 6: 冲刺
(Week 13-16)         (Week 17-20)         (Week 21-24)
可观测性栈           E2E 测试             性能压测 + 调优
灾备方案             安全渗透测试          文档完善
K8s 部署             视觉回归测试          发布准备
                     覆盖率提升            正式发布 v2.0
```

### 9.2 详细阶段分解

#### Phase 1：基石（Week 1-4）🔴 P0

| 周 | 任务 | 交付物 |
|----|------|--------|
| W1 | Alembic 初始化 + 迁移脚本 | 4 个迁移版本 |
| W1-2 | Database 类 PG 适配 | PG 后端通过全量测试 |
| W2-3 | SQLite → PG 数据迁移工具 | 迁移脚本 + 校验工具 |
| W3 | Redis L2 完整实现 | 全模块缓存策略 + 集成测试 |
| W3-4 | 安全加固（JWT/RBAC/Headers） | 安全中间件 + 审计日志 |
| W4 | CI/CD 流水线完善 | CI 全流程 + Staging 部署 |
| **W4** | **Phase 1 验收** | **1310 测试在 PG 环境下全通过** |

#### Phase 2：数据驱动的前端焕新（Week 5-8）🔴 P0

| 周 | 任务 | 交付物 |
|----|------|--------|
| W5 | 设计 Token 体系重构 | tokens/ 目录完整 |
| W5-6 | 玻璃态效果增强（5 层标高） | 5 层玻璃态 + Safari 兼容 |
| W6 | 组件库升级（Button/Input/Select/Dialog 等） | 6 个组件 v2 版本 |
| W6-7 | 动效体系实现 | L1-L4 动效 + 6 个动效组件 |
| W7 | 数据可视化扩展（8 种图表） | 图表组件库 + 交互增强 |
| W7-8 | 图表联动 + 导出 | Crosshair + Brush + PNG 导出 |
| **W8** | **Phase 2 验收** | **Lighthouse >90 + 视觉效果演示** |

#### Phase 3：体验与智能化（Week 9-12）🟡 P1

| 周 | 任务 | 交付物 |
|----|------|--------|
| W9 | API v2 端点 | 统一过滤/排序/分页/字段选择 |
| W9-10 | WebSocket 实时推送 | 4 个 WS 端点 + 前端集成 |
| W10 | 用户体验流程优化 | 快捷键 + 批量操作 + 自动保存 |
| W10-11 | 表单重构（React Hook Form + Zod） | 全站表单标准化 |
| W11 | 商业化完善 | 用量计量 + 账单 + 升级引导 |
| W11-12 | 国际化扩展（+ja）+ 无障碍 | 3 语言 + WCAG AA |
| **W12** | **Phase 3 验收** | **全功能演示 + 无障碍审计通过** |

#### Phase 4：运维成熟（Week 13-16）🟡 P1

| 周 | 任务 | 交付物 |
|----|------|--------|
| W13 | Prometheus 全量指标 | Node/PG/Redis Exporter |
| W13-14 | Grafana 5 个预置仪表盘 | API/DB/业务/系统/安全 仪表盘 |
| W14 | AlertManager 告警规则 | 10+ 告警规则 + 通知渠道 |
| W15 | Loki 日志聚合 | 日志查询 + Grafana 关联 |
| W15-16 | 灾备方案 | 备份脚本 + 恢复演练 |
| W16 | K8s 部署配置（Helm Chart） | 基础 K8s 部署 |
| **W16** | **Phase 4 验收** | **全栈可观测 + 灾备演练通过** |

#### Phase 5：质量铁壁（Week 17-20）🟢 P2

| 周 | 任务 | 交付物 |
|----|------|--------|
| W17 | Playwright E2E 测试（10+ 旅程） | 关键用户旅程自动化 |
| W17-18 | 前端组件/集成测试扩展 | 前端测试 130+ |
| W18 | 安全渗透测试 | OWASP Top 10 报告 |
| W18-19 | 视觉回归测试 | Percy/Chromatic 基线 |
| W19 | 后端测试扩展 | 后端测试 1300+ |
| W19-20 | 覆盖率提升 + CI 质量门禁 | 覆盖率 >85% |
| **W20** | **Phase 5 验收** | **1300+ 测试 + 安全报告零高危** |

#### Phase 6：冲刺发布（Week 21-24）🟢 P2

| 周 | 任务 | 交付物 |
|----|------|--------|
| W21 | 500 并发性能压测 | 压测报告 + 优化 |
| W21-22 | 性能瓶颈修复 | P95 <200ms |
| W22-23 | 文档完善（API 文档、运维手册、用户指南） | 3 份完整文档 |
| W23 | 发布准备（Changelog、Migration Guide） | 发布说明 |
| **W24** | **v2.0 正式发布 🚀** | **生产就绪** |

---

## 10. 风险与缓解

### 10.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| PG 迁移数据丢失 | 中 | 严重 | 迁移前完整备份 + 逐表校验 + 回滚方案 |
| Redis 引入增加运维复杂度 | 中 | 中 | 哨兵模式 + 自动故障转移 + 降级到 L1-only |
| WebSocket 连接数爆炸 | 低 | 中 | 连接数限制 + 心跳超时回收 + 水平扩展 |
| 前端动效性能下降 | 中 | 中 | 低端设备降级 + prefers-reduced-motion + 性能预算 |
| Safari 玻璃态兼容性 | 高 | 低 | -webkit- 前缀降级 + 渐进增强 |
| K8s 部署学习曲线 | 中 | 中 | 先完善 Docker Compose 生产版，K8s 设为 Phase 4 目标 |

### 10.2 项目风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| 人力不足（单人开发） | 高 | 高 | 优先级严格排序 P0→P1→P2，每阶段可独立交付 |
| 范围蔓延 | 中 | 中 | 严格按计划执行，新需求进 backlog |
| 时间超期 | 中 | 中 | 24 周含缓冲，核心 P0 12 周可交付 MVP |
| 测试覆盖不足导致回归 | 中 | 高 | 每个 Phase 结束前全量测试 + 自动化质量门禁 |

### 10.3 风险登记册

| ID | 风险描述 | 状态 | 负责人 | 下次审查 |
|----|---------|------|--------|---------|
| R1 | SQLite → PG 数据迁移完整性 | 🟡 监控中 | - | W3 |
| R2 | Redis 缓存雪崩 | 🟢 已缓解 | - | W4 |
| R3 | 前端性能预算超标 | 🔴 需关注 | - | W7 |
| R4 | Safari 玻璃态降级 | 🟡 监控中 | - | W6 |

---

## 11. 替代方案被拒原因

### 11.1 数据库：MySQL 替代 PostgreSQL

- **决策**: 选择 PostgreSQL
- **原因**: (1) JSONB 类型对分析查询至关重要；(2) PG 的物化视图和分区表满足聚合查询需求；(3) 团队已有 PG 经验；(4) PG 扩展生态更丰富（pgvector 未来可能用于向量搜索）

### 11.2 前端：Next.js 替代 Vite SPA

- **决策**: 保持 Vite SPA
- **原因**: (1) 应用是后台管理面板，非内容网站，SEO 非关键需求；(2) SPA 部署简单（nginx 静态文件）；(3) 全量迁移成本高（18 页面重写）；(4) 未来可渐进迁移（Next.js 支持逐步采用）

### 11.3 缓存：仅使用 L1 内存缓存

- **决策**: L1 + L2（Redis）双层
- **原因**: (1) 多实例部署时 L1 缓存不一致；(2) 速率限制和幂等键需要共享存储；(3) Redis 已在依赖中，增量成本低

### 11.4 任务队列：Celery 替代 APScheduler

- **决策**: 保持 APScheduler，按需评估 ARQ
- **原因**: (1) 当前任务量不需要 Celery 的重量级基础设施；(2) APScheduler 已能满足定时报告需求；(3) 如需更复杂的异步任务，ARQ（基于 Redis）比 Celery 更轻量

---

## 12. 附录

### 12.1 技术栈版本目标

| 组件 | v1.0 版本 | v2.0 目标版本 |
|------|----------|---------------|
| Python | 3.12+ | 3.12+ |
| FastAPI | 0.136+ | 0.140+ |
| SQLAlchemy | 2.0+ | 2.0+ |
| PostgreSQL | - | 16 |
| Redis | - | 7 |
| React | 19 | 19+ |
| Vite | 8 | 8+ |
| TypeScript | 6 | 6+ |
| Tailwind CSS | 4 | 4+ |
| Framer Motion | 12 | 12+ |
| @base-ui/react | 1.5 | 1.6+ |
| Recharts | 3.8 | 3.10+ |

### 12.2 关键成功指标（复盘用）

| 指标 | 当前基线 | v2.0 目标 | 测量方法 |
|------|---------|-----------|---------|
| 后端测试数量 | 1310 | 1300+ | pytest --collect-only |
| 前端测试数量 | ~60 | 130+ | vitest run --reporter=json |
| E2E 测试数量 | 1 | 10+ | Playwright report |
| API P95 延迟 | 未测量 | <200ms | Locust + Prometheus |
| Lighthouse Performance | 未测量 | >90 | Lighthouse CI |
| 测试覆盖率 | 未测量 | >85% | pytest-cov |
| 安全漏洞（高危） | 未扫描 | 0 | Safety + Bandit + OWASP ZAP |
| 无障碍审计 | 未审计 | 0 严重问题 | axe-core |
| 缓存命中率 | 0 (L2 未启用) | >80% | Prometheus |
| 多语言支持 | 2 | 3 | i18n key count |

### 12.3 文档产出清单

| 文档 | 路径 | Phase |
|------|------|-------|
| 数据库迁移指南 | `docs/guides/database-migration.md` | Phase 1 |
| 设计系统文档 | `frontend/storybook/` | Phase 2 |
| API v2 文档 | OpenAPI `/api/v2/docs` | Phase 3 |
| 运维手册 | `docs/guides/operations.md` | Phase 4 |
| 安全白皮书 | `docs/security.md` | Phase 5 |
| v2.0 发布说明 | `CHANGELOG.md` | Phase 6 |

### 12.4 参考资源

- Google Design Doc 模板: [go/design-doc](https://www.anthropic.com/news/effective-design-docs)
- WCAG 2.1 AA 标准: [w3.org/WAI/WCAG21](https://www.w3.org/TR/WCAG21/)
- OWASP Top 10 (2021): [owasp.org/Top10](https://owasp.org/www-project-top-ten/)
- 12-Factor App: [12factor.net](https://12factor.net/)

---

> **文档状态**: 📋 待评审
> **预计总工期**: 24 周（核心 P0 12 周可交付）
> **下一步**: 评审通过后启动 Phase 1（基石阶段）
> **最后更新**: 2026-06-23
