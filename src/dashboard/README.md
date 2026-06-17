# Dashboard — Streamlit 仪表盘

> ⚠️ **DEPRECATED (2026-06-10): 此 Streamlit 仪表盘已被 React 前端替代。**
> 请使用 `frontend/` 目录下的 React 19 SPA（17 页完整体验）。
> Streamlit 版本仅保留向后兼容，将在 v2.0 中移除。

基于 Streamlit 的 Web 仪表盘，提供成本监控、分析、优化、管理的可视化界面。

## 结构

```
dashboard/
├── __init__.py              # 仪表盘入口（show_overview）
├── api_client.py            # API 客户端
├── theme.py                 # Apple Glassmorphism 主题
├── components/              # 可复用组件
│   ├── charts/              # 图表组件（成本趋势、模型分布等）
│   ├── constants.py         # 常量
│   ├── export.py            # 数据导出（CSV）
│   ├── filters.py           # 日期范围过滤器
│   └── metrics.py           # KPI 指标卡片
├── pages/                   # 页面
│   ├── advanced_analytics.py  # 高级分析
│   ├── agent.py             # AI 代理
│   ├── alerts_page.py       # 告警
│   ├── analysis.py          # 分析洞察
│   ├── auth.py              # 账户
│   ├── budgets.py           # 预算管理
│   ├── model_compare.py     # 模型对比
│   ├── monitoring.py        # 系统监控
│   ├── optimizations.py     # 优化规则
│   ├── organizations.py     # 组织管理
│   ├── projects.py          # 项目管理
│   ├── prompt_optimizer.py  # 提示词优化
│   ├── root_cause.py        # 根因分析
│   ├── sessions.py          # 会话
│   └── settings_page.py     # 设置
└── data_queries/            # 数据查询
```

## 启动

```bash
python app.py --dashboard
```
