"""报告生成流水线。

从所有分析模块收集数据，通过 Jinja2 渲染 HTML，再通过 WeasyPrint 转换为 PDF。
设计为既可交互使用（仪表盘），也可自动使用（stop hook）。
"""

import os
from datetime import datetime
from pathlib import Path

from src.analysis.auto_apply import get_apply_stats
from src.analysis.recommendations import generate_recommendations
from src.analysis.trend_analyzer import (
    analyze_cost_trend,
    analyze_project_trends,
    get_cost_savings_summary,
    project_monthly_cost,
)
from src.core.database import Database

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_REPORT_DIR = Path(__file__).parent.parent.parent / "reports"


def collect_report_data(db: Database) -> dict:
    """Gather all data needed for a report from the database."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    total_row = db.fetch_one(
        "SELECT COUNT(*) as cnt, COALESCE(SUM(total_cost_rmb), 0) as cost, "
        "COALESCE(SUM(total_input_tokens + total_output_tokens), 0) as tokens "
        "FROM cost_summaries"
    )
    project_row = db.fetch_one("SELECT COUNT(DISTINCT project_name) as cnt FROM cost_summaries")

    sessions = total_row["cnt"] if total_row else 0
    total_cost = total_row["cost"] if total_row else 0
    total_tokens = total_row["tokens"] if total_row else 0
    avg_efficiency = int(total_tokens / total_cost) if total_cost > 0 else 0

    trend = analyze_cost_trend(db)
    projection = project_monthly_cost(db)
    savings_summary = get_cost_savings_summary(db)
    apply_stats = get_apply_stats(db)
    recs = generate_recommendations(db)[:10]
    projects_df = analyze_project_trends(db)

    first_row = db.fetch_one("SELECT MIN(created_at) as first FROM cost_summaries")
    last_row = db.fetch_one("SELECT MAX(created_at) as last FROM cost_summaries")
    period_start = first_row["first"] if first_row and first_row["first"] else "N/A"
    period_end = last_row["last"] if last_row and last_row["last"] else "N/A"

    return {
        "generated_at": now,
        "period": {"start": str(period_start)[:10], "end": str(period_end)[:10]},
        "kpi": {
            "total_cost_rmb": round(total_cost, 4),
            "total_sessions": sessions,
            "total_tokens": total_tokens,
            "avg_tokens_per_rmb": avg_efficiency,
            "total_projects": project_row["cnt"] if project_row else 0,
        },
        "trend": trend,
        "projection": projection,
        "savings": savings_summary,
        "apply_stats": apply_stats,
        "recommendations": recs,
        "projects": projects_df.to_dict(orient="records") if not projects_df.empty else [],
    }


def render_html(data: dict, template_path: str | None = None) -> str:
    """Render the HTML report using Jinja2 template."""
    from jinja2 import Environment, FileSystemLoader

    loader_path = str(template_path or _TEMPLATE_DIR)
    env = Environment(loader=FileSystemLoader(loader_path), autoescape=True)
    template = env.get_template("cost_report.html")
    return template.render(**data)
def render_pdf(html_content: str, output_path: str | None = None) -> bytes:
    """Convert HTML to PDF using WeasyPrint. Returns PDF bytes."""
    try:
        from weasyprint import HTML
        pdf_bytes = HTML(string=html_content).write_pdf()
    except Exception as e:
        raise RuntimeError(f"WeasyPrint PDF 生成失败：{e}") from e

    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(pdf_bytes)

    return pdf_bytes  # type: ignore[no-any-return]
def generate_report(db: Database, output_dir: str | None = None,
                    format: str = "pdf") -> dict:
    """Full report generation pipeline.

    Args:
        db: Database instance.
        output_dir: Directory to write output files (default: reports/).
        format: "pdf" or "html".

    Returns:
        Dict with html_path, pdf_path, generated_at, session_count.
    """
    output_dir = output_dir or str(_REPORT_DIR)
    os.makedirs(output_dir, exist_ok=True)

    data = collect_report_data(db)
    html = render_html(data)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result = {
        "generated_at": data["generated_at"],
        "session_count": data["kpi"]["total_sessions"],
    }

    html_path = os.path.join(output_dir, f"cost_report_{timestamp}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    result["html_path"] = html_path

    if format == "pdf":
        pdf_path = os.path.join(output_dir, f"cost_report_{timestamp}.pdf")
        try:
            render_pdf(html, pdf_path)
            result["pdf_path"] = pdf_path
        except RuntimeError as e:
            result["pdf_error"] = str(e)
            result["pdf_path"] = None

    return result
