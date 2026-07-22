# AI Cost Control — Vision Pro 风格 UI 全站改造
# Claude Code 系统提示词
# 必须仔细阅读下面每一行严格按照以下步骤进行操作，不能有任何偏差。
---

## 🎯 任务目标

将当前 AI Cost Control 项目的前端 UI 全面升级为 **Apple Vision Pro 磨砂玻璃深色风格**。
目标效果：深色沉浸式背景 + 半透明毛玻璃卡片 + 圆润胶囊控件 + 精密字体层次 + 克制微动效。

---

## 📁 第一步：项目扫描（必须先做）

```
请先执行以下扫描，告诉我结果再开始任何修改：

1. 列出项目技术栈（React/Vue/Next.js？CSS方案是什么？Tailwind/CSS Modules/styled-components？）
2. 找到全局样式入口文件路径
3. 找到以下组件的文件位置：
   - 侧边栏 Sidebar
   - 顶部导航 Header/Topbar
   - 会话列表页 SessionList
   - 筛选工具栏 FilterBar
   - 数据表格 Table
   - 分页组件 Pagination
4. 找到 i18n 配置文件，定位 "common.totalItems" 这个 key
5. 确认是否有现有的 theme/token 文件
```

---

## 🎨 第二步：注入 Design Token 系统

### 在全局 CSS / 主题文件中添加以下变量：

```css
/* ===== AI Cost Control — Vision Pro Design Tokens ===== */
:root {
  /* 背景层次 */
  --vp-bg-base:       #1c1c1e;
  --vp-bg-surface:    rgba(36, 36, 42, 0.92);
  --vp-bg-card:       rgba(255, 255, 255, 0.06);
  --vp-bg-card-hover: rgba(255, 255, 255, 0.09);
  --vp-bg-elevated:   rgba(255, 255, 255, 0.08);
  --vp-bg-pill:       rgba(255, 255, 255, 0.08);
  --vp-bg-pill-active:rgba(59, 130, 246, 0.20);

  /* 边框 */
  --vp-border:        rgba(255, 255, 255, 0.08);
  --vp-border-strong: rgba(255, 255, 255, 0.12);
  --vp-border-active: rgba(59, 130, 246, 0.40);

  /* 文字层次 */
  --vp-text-primary:   #ffffff;
  --vp-text-secondary: rgba(255, 255, 255, 0.55);
  --vp-text-muted:     rgba(255, 255, 255, 0.28);
  --vp-text-disabled:  rgba(255, 255, 255, 0.18);

  /* 强调色 */
  --vp-accent-blue:       #3b82f6;
  --vp-accent-blue-dim:   rgba(59, 130, 246, 0.80);
  --vp-accent-blue-bg:    rgba(59, 130, 246, 0.20);
  --vp-accent-blue-text:  #93c5fd;
  --vp-accent-green:      #34d399;
  --vp-accent-green-bg:   rgba(52, 211, 153, 0.12);
  --vp-accent-purple:     #a5b4fc;
  --vp-accent-purple-bg:  rgba(129, 140, 248, 0.16);
  --vp-accent-red:        #f87171;
  --vp-accent-amber:      #fbbf24;

  /* 字体 */
  --vp-font: -apple-system, BlinkMacSystemFont, "SF Pro Text",
             "Helvetica Neue", Arial, sans-serif;
  --vp-font-mono: "SF Mono", "Fira Code", Consolas, monospace;

  /* 圆角 */
  --vp-radius-sm:   8px;
  --vp-radius-md:   12px;
  --vp-radius-lg:   16px;
  --vp-radius-xl:   20px;
  --vp-radius-pill: 999px;

  /* 动效 */
  --vp-ease:     cubic-bezier(0.16, 1, 0.3, 1);
  --vp-duration: 150ms;
}
```

### 如果项目使用 Tailwind，在 `tailwind.config.js` 额外扩展：

```js
theme: {
  extend: {
    colors: {
      'vp-blue':   '#3b82f6',
      'vp-green':  '#34d399',
      'vp-purple': '#a5b4fc',
    },
    borderRadius: {
      'vp-pill': '999px',
      'vp-lg':   '16px',
      'vp-xl':   '20px',
    },
    fontFamily: {
      'vp': ['-apple-system', 'BlinkMacSystemFont', '"SF Pro Text"', 'sans-serif'],
    }
  }
}
```

---

## 🐛 第三步：修复 Bug（P0 优先）

### Bug 1：i18n key 未翻译

找到 `common.totalItems` 这个 i18n key，确保它正确显示为：
```
共 {n} 条记录
```
- 在 i18n 语言文件（zh-CN.json 或类似）中添加/修正该 key
- 确认页面实际渲染时传入了正确的数量参数
- 修改后页面标题区应显示："共 128 条记录"（数字为实际数据）

---

## 🖥 第四步：页面根容器

```css
/* 应用到 body 或最外层 layout wrapper */
body, #app, #root {
  background-color: var(--vp-bg-base);
  font-family: var(--vp-font);
  color: var(--vp-text-primary);
  min-height: 100vh;
}
```

---

## 📐 第五步：侧边栏 Sidebar 改造

### 目标效果
- 宽度：64px（仅图标，无文字）
- 背景：`var(--vp-bg-surface)` + 右侧 `1px var(--vp-border)` 分割线
- 圆润胶囊形图标按钮，激活态有蓝色背景
- 顶部 Logo 区域是品牌色圆角方块

### 样式规范

```css
.sidebar {
  width: 64px;
  background: var(--vp-bg-surface);
  border-right: 1px solid var(--vp-border);
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 18px 0;
  gap: 6px;
}

.sidebar-logo {
  width: 38px;
  height: 38px;
  background: var(--vp-accent-blue-dim);
  border-radius: var(--vp-radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 14px;
}

.nav-item {
  width: 42px;
  height: 42px;
  border-radius: var(--vp-radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(255,255,255,0.35);
  font-size: 18px;
  cursor: pointer;
  transition: all var(--vp-duration) var(--vp-ease);
  position: relative;
}

.nav-item:hover {
  background: var(--vp-bg-elevated);
  color: rgba(255,255,255,0.75);
}

.nav-item.active {
  background: rgba(255,255,255,0.12);
  color: #ffffff;
}

/* 通知红点 */
.nav-badge {
  position: absolute;
  top: 6px; right: 6px;
  width: 16px; height: 16px;
  background: var(--vp-accent-blue);
  border-radius: 50%;
  font-size: 9px; font-weight: 600; color: #fff;
  display: flex; align-items: center; justify-content: center;
  border: 1.5px solid var(--vp-bg-base);
}
```

---

## 🔝 第六步：顶部导航栏 Topbar 改造

```css
.topbar {
  height: 52px;
  background: var(--vp-bg-surface);
  border-bottom: 1px solid var(--vp-border);
  display: flex;
  align-items: center;
  padding: 0 20px;
  gap: 12px;
}

/* 应用名称 */
.app-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--vp-text-primary);
  letter-spacing: -0.01em;
}

/* 面包屑副标题 */
.breadcrumb {
  font-size: 12px;
  color: var(--vp-text-muted);
  margin-top: 1px;
}

/* 搜索框 */
.search-bar {
  height: 30px;
  background: var(--vp-bg-elevated);
  border: 1px solid var(--vp-border-strong);
  border-radius: var(--vp-radius-pill);
  display: flex; align-items: center;
  gap: 7px; padding: 0 14px;
  margin-left: auto;
  min-width: 200px;
}

.search-bar input {
  background: transparent;
  border: none; outline: none;
  font-size: 12px;
  color: var(--vp-text-secondary);
  font-family: var(--vp-font);
}

/* 右侧图标按钮 */
.topbar-icon-btn {
  width: 30px; height: 30px;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  color: rgba(255,255,255,0.45);
  font-size: 16px; cursor: pointer;
  transition: all var(--vp-duration);
}
.topbar-icon-btn:hover {
  background: var(--vp-bg-elevated);
  color: #fff;
}
```

---

## 📊 第七步：页面标题区 + KPI 卡片（新增）

在会话列表页顶部增加三张数据概览卡片（对标参考图顶部统计卡）：

```html
<!-- 页面标题 -->
<div class="page-header">
  <h1 class="page-title">会话列表</h1>
  <span class="page-count">共 {{ totalItems }} 条</span>
</div>

<!-- KPI 卡片行（新增） -->
<div class="kpi-row">
  <div class="kpi-card">
    <div class="kpi-label">本月总费用</div>
    <div class="kpi-value">¥2.84</div>
    <div class="kpi-sub kpi-up">↑ +12.3% 较上月</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">总 Token 用量</div>
    <div class="kpi-value">847K</div>
    <div class="kpi-sub kpi-muted">Input 612K · Output 235K</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">活跃会话</div>
    <div class="kpi-value">{{ totalItems }}</div>
    <div class="kpi-sub kpi-muted">{{ projectCount }} 项目 · {{ modelCount }} 模型</div>
  </div>
</div>
```

```css
.page-header {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 16px;
}

.page-title {
  font-size: 19px;
  font-weight: 600;
  color: var(--vp-text-primary);
  letter-spacing: -0.02em;
}

.page-count {
  font-size: 12px;
  color: var(--vp-text-muted);
  background: var(--vp-bg-elevated);
  padding: 2px 10px;
  border-radius: var(--vp-radius-pill);
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  margin-bottom: 14px;
}

.kpi-card {
  background: var(--vp-bg-card);
  border: 1px solid var(--vp-border);
  border-radius: var(--vp-radius-lg);
  padding: 14px 16px;
}

.kpi-label {
  font-size: 11px;
  color: var(--vp-text-muted);
  margin-bottom: 6px;
  letter-spacing: 0.02em;
}

.kpi-value {
  font-size: 22px;
  font-weight: 600;
  color: var(--vp-text-primary);
  letter-spacing: -0.03em;
  line-height: 1;
}

.kpi-sub { font-size: 11px; margin-top: 4px; }
.kpi-up   { color: var(--vp-accent-green); }
.kpi-down { color: var(--vp-accent-red); }
.kpi-muted{ color: rgba(255,255,255,0.28); }
```

---

## 🔍 第八步：筛选工具栏 FilterBar 改造

```css
.filter-bar {
  background: var(--vp-bg-card);
  border: 1px solid var(--vp-border);
  border-radius: var(--vp-radius-lg);
  padding: 12px 14px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

/* 胶囊形控件（下拉、日期选择器） */
.filter-pill {
  height: 28px;
  padding: 0 12px;
  background: var(--vp-bg-pill);
  border: 1px solid var(--vp-border-strong);
  border-radius: var(--vp-radius-pill);
  display: flex; align-items: center; gap: 5px;
  font-size: 12px;
  color: rgba(255,255,255,0.75);
  cursor: pointer;
  font-family: var(--vp-font);
  transition: all var(--vp-duration) var(--vp-ease);
}

.filter-pill:hover {
  background: var(--vp-bg-elevated);
  border-color: var(--vp-border-active);
}

/* 激活态（已选中的 pill） */
.filter-pill.active {
  background: var(--vp-bg-pill-active);
  border-color: var(--vp-border-active);
  color: var(--vp-accent-blue-text);
}

/* 分隔线 */
.filter-sep {
  width: 1px; height: 18px;
  background: var(--vp-border-strong);
  margin: 0 2px;
}

/* 主按钮 */
.btn-primary {
  height: 28px; padding: 0 14px;
  background: var(--vp-accent-blue);
  border: none; border-radius: var(--vp-radius-pill);
  font-size: 12px; font-weight: 500; color: #fff;
  cursor: pointer; font-family: var(--vp-font);
  display: flex; align-items: center; gap: 5px;
  transition: opacity var(--vp-duration);
}
.btn-primary:hover { opacity: 0.88; }

/* 次级按钮 */
.btn-ghost {
  height: 28px; padding: 0 12px;
  background: transparent;
  border: 1px solid var(--vp-border-strong);
  border-radius: var(--vp-radius-pill);
  font-size: 12px;
  color: var(--vp-text-secondary);
  cursor: pointer; font-family: var(--vp-font);
  transition: all var(--vp-duration);
}
.btn-ghost:hover {
  background: var(--vp-bg-elevated);
  color: var(--vp-text-primary);
}
```

---

## 📋 第九步：数据表格 Table 改造

```css
.table-card {
  background: var(--vp-bg-card);
  border: 1px solid var(--vp-border);
  border-radius: var(--vp-radius-lg);
  overflow: hidden;
}

/* 表头 */
.table-card thead tr {
  background: rgba(255,255,255,0.04);
}

.table-card th {
  padding: 0 14px;
  height: 36px;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  color: var(--vp-text-muted);
  text-align: left;
  border-bottom: 1px solid var(--vp-border);
  white-space: nowrap;
}

/* 数据行 */
.table-card td {
  padding: 0 14px;
  height: 50px;
  border-bottom: 1px solid rgba(255,255,255,0.05);
  vertical-align: middle;
}

.table-card tr:last-child td { border-bottom: none; }

.table-card tbody tr {
  transition: background var(--vp-duration) var(--vp-ease);
}

.table-card tbody tr:hover {
  background: var(--vp-bg-card-hover);
}

/* 各列单元格样式 */

/* 会话ID — 等宽字体，低饱和 */
.cell-id {
  font-family: var(--vp-font-mono);
  font-size: 11px;
  color: rgba(255,255,255,0.32);
}

/* 项目名 — 蓝色高亮 */
.cell-project {
  font-size: 12px;
  font-weight: 500;
  color: #60a5fa;
}

/* 模型 Tag — pro 用紫色，flash 用绿色 */
.model-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 500;
}

.model-tag.pro {
  background: var(--vp-accent-purple-bg);
  color: var(--vp-accent-purple);
}

.model-tag.flash {
  background: var(--vp-accent-green-bg);
  color: var(--vp-accent-green);
}

/* 判断逻辑：模型名包含 "flash" → flash 样式，否则 → pro 样式 */

/* 时间 */
.cell-time {
  font-size: 12px;
  color: var(--vp-text-secondary);
}

/* 时长 */
.cell-duration {
  font-size: 13px;
  font-weight: 500;
  color: var(--vp-text-primary);
}

/* Token 数 — 等宽，低饱和 */
.cell-tokens {
  font-family: var(--vp-font-mono);
  font-size: 11px;
  color: rgba(255,255,255,0.40);
  text-align: right;
}

/* 费用 — 等宽，高亮 */
.cell-cost {
  font-family: var(--vp-font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--vp-text-primary);
}

/* 状态 Badge */
.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: var(--vp-radius-pill);
  font-size: 10px;
  font-weight: 500;
}

.status-badge.completed {
  background: var(--vp-accent-green-bg);
  color: var(--vp-accent-green);
}

.status-badge.completed::before {
  content: '';
  width: 4px; height: 4px;
  background: var(--vp-accent-green);
  border-radius: 50%;
}

.status-badge.running {
  background: rgba(59,130,246,0.14);
  color: var(--vp-accent-blue-text);
}

.status-badge.failed {
  background: rgba(248,113,113,0.14);
  color: var(--vp-accent-red);
}
```

### 模型 Tag 渲染逻辑（组件内）

```javascript
// 判断模型类型并应用对应样式类
const getModelClass = (modelName) => {
  if (modelName.includes('flash')) return 'model-tag flash'
  return 'model-tag pro'
}
```

---

## 📄 第十步：分页组件 Pagination 改造

```css
.pagination {
  display: flex;
  align-items: center;
  padding: 10px 14px;
  border-top: 1px solid var(--vp-border);
  gap: 4px;
}

.page-info {
  font-size: 11px;
  color: var(--vp-text-muted);
  margin-right: auto;
}

.page-btn {
  width: 26px; height: 26px;
  border-radius: var(--vp-radius-sm);
  display: flex; align-items: center; justify-content: center;
  font-size: 12px;
  cursor: pointer;
  color: var(--vp-text-secondary);
  transition: all var(--vp-duration);
  border: none; background: transparent;
  font-family: var(--vp-font);
}

.page-btn:hover {
  background: var(--vp-bg-elevated);
  color: var(--vp-text-primary);
}

.page-btn.active {
  background: var(--vp-accent-blue-dim);
  color: #fff;
}
```

---

## ✨ 第十一步：全局微交互

```css
/* 统一过渡，加在全局 */
*, *::before, *::after {
  transition-property: background-color, border-color, color, opacity;
  transition-duration: var(--vp-duration);
  transition-timing-function: var(--vp-ease);
}

/* 禁用默认 outline，改用 focus-visible */
:focus { outline: none; }
:focus-visible {
  outline: 2px solid var(--vp-accent-blue);
  outline-offset: 2px;
  border-radius: var(--vp-radius-sm);
}

/* 可点击元素统一手型 */
button, [role="button"], .nav-item, .filter-pill, .page-btn {
  cursor: pointer;
}

/* 滚动条美化 */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-thumb {
  background: rgba(255,255,255,0.12);
  border-radius: 4px;
}
::-webkit-scrollbar-track { background: transparent; }
```

---

## 📋 执行顺序清单

| 优先级 | 任务 | 验收标准 |
|--------|------|----------|
| **P0** | 扫描项目结构，确认技术栈 | 输出文件路径清单 |
| **P0** | 修复 `common.totalItems` i18n bug | 页面显示"共 N 条记录" |
| **P0** | 注入全局 Design Token CSS 变量 | 变量可在所有组件中引用 |
| **P0** | 全局背景色、字体切换 | 整体呈现深色背景 |
| **P1** | 侧边栏改造 | 64px 图标栏，激活蓝色，圆角图标按钮 |
| **P1** | 顶部导航栏改造 | 深色背景，搜索胶囊，面包屑 |
| **P1** | 表格表头、行高、颜色 | 行高 50px，hover 高亮，表头低饱和 |
| **P1** | 模型 Tag 样式（pro/flash 分色） | purple/green 区分 |
| **P1** | 状态 Badge（圆点胶囊） | 绿色半透明背景 |
| **P2** | 筛选工具栏胶囊化 | 所有控件变圆角胶囊 |
| **P2** | 新增 KPI 统计卡片行 | 三张半透明卡片 |
| **P2** | 费用/Token 列等宽字体 | 使用 SF Mono fallback |
| **P3** | 分页组件改造 | 圆角按钮，激活蓝色 |
| **P3** | 全局微交互（过渡、滚动条） | 丝滑过渡动效 |
| **P3** | 响应式检查（宽度 1280px+） | 布局不溢出 |

---

## ⚠️ 注意事项

1. **不要破坏功能逻辑**，只修改样式，不改 JS/TS 业务逻辑
2. **保留原有 class 名**，在其基础上叠加新样式，或用 CSS 变量替换硬编码颜色
3. **每完成一个模块截图确认**，再继续下一个
4. **如果使用 Tailwind**，优先用 Tailwind 工具类实现，其次用 `style=""` 内联覆盖
5. **i18n 文件修改后**，检查其他语言包是否需要同步添加 key

---

## 🖼 目标视觉参考

最终效果应达到：
- 整体氛围：Apple Vision Pro / Linear / Vercel 暗色后台风格
- 背景：`#1c1c1e` 深色底
- 卡片：半透明 `rgba(255,255,255,0.06)` 毛玻璃质感
- 控件：全圆角胶囊形，蓝色激活态
- 表格：无斑马纹，纯 hover 高亮，行高宽松
- 字体：SF Pro 系统字体栈，等宽列用 SF Mono
