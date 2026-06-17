"""根因分析服务 — 验证、调度和持久化。"""

from __future__ import annotations

import json
from typing import Any

from src.analysis.root_cause import perform_root_cause_analysis
from src.analysis.settings_loader import VALID_LLM_PROVIDERS
from src.core.database import Database
from src.utils import parse_json

VALID_FEEDBACK = frozenset({"helpful", "not_helpful"})
VALID_TRIGGER_TYPES = frozenset({"manual", "auto"})
VALID_SEVERITIES = frozenset({"minor", "moderate", "severe"})


class RootCauseServiceError(Exception):
    """Raised when an RCA operation receives invalid parameters."""


class RootCauseService:
    """Business logic for root cause analysis — validation, dispatch, persistence."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def trigger_analysis(
        self, session_ids: list[str], anomaly_data: list[dict] | None = None,
        use_llm: bool = False, llm_provider: str = "ollama",
    ) -> dict[str, Any]:
        """Validate, run RCA, persist, and return result."""
        if not session_ids:
            raise RootCauseServiceError("至少需要一个 session_id")
        if len(session_ids) > 10:
            raise RootCauseServiceError("每次分析最多 10 个会话")
        if use_llm and llm_provider not in VALID_LLM_PROVIDERS:
            raise RootCauseServiceError(
                f"无效的 LLM 提供商 '{llm_provider}'。有效值：{sorted(VALID_LLM_PROVIDERS)}"
            )

        report = perform_root_cause_analysis(
            self._db, session_ids,
            anomaly_data=anomaly_data,
            use_llm=use_llm,
            llm_provider=llm_provider,
        )

        # Serialize JSON fields for storage
        def _safe_dumps(obj):
            return json.dumps(obj, ensure_ascii=False, default=str) if obj else None

        entry = {
            "anomaly_ids": _safe_dumps(anomaly_data) if anomaly_data else None,
            "session_ids": _safe_dumps(session_ids),
            "trigger_type": "auto" if anomaly_data else "manual",
            "severity": report["severity"],
            "confidence_score": report["confidence_score"],
            "evidence_json": _safe_dumps(report.get("evidence", {})),
            "rule_patterns_json": _safe_dumps(report.get("pattern_matches", [])),
            "llm_findings_text": _safe_dumps(report.get("llm_findings")),
            "primary_cause": report["primary_cause"],
            "root_cause_description": report.get("root_cause_description"),
            "contributing_factors": _safe_dumps(report.get("contributing_factors", [])),
            "recommendations": _safe_dumps(report.get("recommendations", [])),
            "total_cost_impact_rmb": report.get("total_cost_impact_rmb", 0.0),
            "llm_used": report.get("llm_used", False),
            "llm_provider": report.get("llm_provider"),
        }
        analysis_id = self._db.upsert_root_cause_analysis(entry)
        return self.get_analysis(analysis_id)

    def get_analysis(self, analysis_id: int) -> dict[str, Any]:
        """Fetch a single RCA result, deserializing JSON fields."""
        row = self._db.get_root_cause_analysis(analysis_id)
        if not row:
            raise RootCauseServiceError(f"根因分析 {analysis_id} 未找到")
        return self._deserialize_result(row)

    def list_analyses(
        self, limit: int = 20, offset: int = 0,
        severity: str | None = None, trigger_type: str | None = None,
    ) -> dict[str, Any]:
        """List RCA results with pagination."""
        if severity and severity not in VALID_SEVERITIES:
            raise RootCauseServiceError(
                f"无效的严重程度 '{severity}'。有效值：{sorted(VALID_SEVERITIES)}"
            )
        if trigger_type and trigger_type not in VALID_TRIGGER_TYPES:
            raise RootCauseServiceError(
                f"无效的触发类型 '{trigger_type}'。有效值：{sorted(VALID_TRIGGER_TYPES)}"
            )

        rows = self._db.list_root_cause_analyses(
            limit=limit, offset=offset, severity=severity, trigger_type=trigger_type,
        )
        total = self._db.count_root_cause_analyses(
            severity=severity, trigger_type=trigger_type,
        )
        items = [self._deserialize_list_item(r) for r in rows]
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def submit_feedback(
        self, analysis_id: int, feedback: str, note: str | None = None,
    ) -> dict[str, Any]:
        """Submit thumbs-up/down feedback for an analysis."""
        if feedback not in VALID_FEEDBACK:
            raise RootCauseServiceError(
                f"无效的反馈 '{feedback}'。有效值：{sorted(VALID_FEEDBACK)}"
            )
        ok = self._db.update_rca_feedback(analysis_id, feedback, note)
        if not ok:
            raise RootCauseServiceError(f"根因分析 {analysis_id} 未找到")
        return self.get_analysis(analysis_id)

    def delete_analysis(self, analysis_id: int) -> bool:
        ok = self._db.delete_root_cause_analysis(analysis_id)
        if not ok:
            raise RootCauseServiceError(f"根因分析 {analysis_id} 未找到")
        return True

    def _deserialize_result(self, row) -> dict[str, Any]:
        """Convert database row to API response dict, parsing JSON fields."""
        r = dict(row)
        session_ids = parse_json(r.get("session_ids"), [])
        pattern_matches = parse_json(r.get("rule_patterns_json"), [])
        recommendations = parse_json(r.get("recommendations"), [])
        contributing_factors = parse_json(r.get("contributing_factors"), [])

        llm_summary = None
        llm_findings_raw = r.get("llm_findings_text")
        if llm_findings_raw:
            try:
                llm_data = json.loads(llm_findings_raw) if isinstance(llm_findings_raw, str) else llm_findings_raw
                explanation = llm_data.get("explanation", "")
                llm_summary = explanation[:300] if explanation else None
            except (json.JSONDecodeError, TypeError):
                pass

        return {
            "id": r["id"],
            "session_ids": session_ids,
            "trigger_type": r["trigger_type"],
            "severity": r["severity"],
            "confidence_score": r["confidence_score"],
            "primary_cause": r.get("primary_cause"),
            "root_cause_description": r.get("root_cause_description"),
            "contributing_factors": contributing_factors,
            "patterns_matched": pattern_matches,
            "recommendations": recommendations,
            "total_cost_impact_rmb": r["total_cost_impact_rmb"],
            "llm_used": bool(r["llm_used"]),
            "llm_provider": r.get("llm_provider"),
            "llm_summary": llm_summary,
            "feedback": r.get("feedback"),
            "feedback_note": r.get("feedback_note"),
            "created_at": str(r["created_at"]) if r.get("created_at") else None,
        }

    def _deserialize_list_item(self, row) -> dict[str, Any]:
        r = dict(row)
        session_ids = parse_json(r.get("session_ids"), [])
        return {
            "id": r["id"],
            "session_count": len(session_ids),
            "trigger_type": r["trigger_type"],
            "severity": r["severity"],
            "primary_cause": r.get("primary_cause"),
            "confidence_score": r["confidence_score"],
            "total_cost_impact_rmb": r["total_cost_impact_rmb"],
            "llm_used": bool(r["llm_used"]),
            "feedback": r.get("feedback"),
            "created_at": str(r["created_at"]) if r.get("created_at") else None,
        }
