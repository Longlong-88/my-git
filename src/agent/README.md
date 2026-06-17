# Agent — 智能优化代理

基于 LLM 的成本优化智能体，自动分析瓶颈并生成优化方案。

## 模块

| 文件 | 功能 |
|------|------|
| `optimization_agent.py` | 优化代理主控逻辑 |
| `optimization_planner.py` | 优化方案规划器 |
| `bottleneck_analyzer.py` | 瓶颈分析器 |

## 对外接口

```python
from src.agent import OptimizationAgent, analyze_bottlenecks, create_plan
```
