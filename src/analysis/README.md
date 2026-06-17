# Analysis — 成本分析引擎

核心分析模块，覆盖成本归因、异常检测、预测、趋势分析等。

## 模块

| 文件 | 功能 |
|------|------|
| `anomaly_detector.py` | 多策略异常检测（IQR + 移动平均 + 集成） |
| `cost_attribution.py` | 六维度成本归因分析 |
| `cost_predictor.py` | 五方法成本预测（SMA/EMA/双EMA/线性/集成） |
| `period_comparison.py` | 环比对比分析 |
| `rule_engine.py` | 优化规则引擎 |
| `trend_analyzer.py` | 成本趋势分析 |
| `auto_apply.py` | 自动应用优化规则 |
| `model_router.py` | 模型路由分析 |
| `nlq_engine.py` | 自然语言查询引擎 |
| `recommendations.py` | 优化建议生成 |
| `root_cause.py` | 根因分析 |
| `settings_loader.py` | 配置加载器 |
