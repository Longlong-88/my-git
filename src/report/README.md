# Report — 报告生成

成本分析报告生成模块，支持 PDF 和 HTML 格式。

## 结构

```
report/
├── __init__.py
├── report_generator.py      # 报告生成主逻辑
└── templates/               # Jinja2 模板
    ├── cost_report.html     # HTML 报告模板
    └── report.css           # 报告样式
```

## 使用

```python
from src.report.report_generator import generate_report

result = generate_report(db, format="pdf")  # 或 "html"
# result: {"pdf_path": "...", "html_path": "...", "session_count": N}
```
