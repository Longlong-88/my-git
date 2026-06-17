"""OptimizationRuleRepository — queries for the optimization_rules table."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.data.models.optimization_rule import OptimizationRuleModel
from src.data.repositories.base import BaseRepository


class OptimizationRuleRepository(BaseRepository):
    SEED_RULE_IDS = frozenset(range(1, 9))

    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_enabled(self) -> list[OptimizationRuleModel]:
        return self._session.query(OptimizationRuleModel).filter_by(enabled=True).all()
    def get_by_type(self, rule_type: str) -> list[OptimizationRuleModel]:
        return self._session.query(OptimizationRuleModel).filter_by(rule_type=rule_type).all()
    def find_by_name(self, name: str) -> OptimizationRuleModel | None:
        return (
            self._session.query(OptimizationRuleModel)
            .filter_by(rule_name=name)
            .first()
        )

    def get_all(self) -> list[OptimizationRuleModel]:  # type: ignore[override]
        return self._session.query(OptimizationRuleModel).order_by(OptimizationRuleModel.id).all()
    def toggle_enabled(self, rule_id: int, enabled: bool) -> bool:
        rule = self.get_by_id(OptimizationRuleModel, rule_id)
        if rule is None:
            return False
        rule.enabled = enabled
        return True

    def create_rule(
        self,
        rule_name: str,
        rule_type: str,
        suggestion: str,
        severity: str = "medium",
        condition_sql: str | None = None,
        threshold: float = 0.0,
        enabled: bool = True,
    ) -> OptimizationRuleModel:
        rule = OptimizationRuleModel(
            rule_name=rule_name,
            rule_type=rule_type,
            suggestion=suggestion,
            severity=severity,
            condition_sql=condition_sql,
            threshold=threshold,
            enabled=enabled,
        )
        self.add(rule)
        return rule

    def update_rule(self, rule_id: int, **kwargs) -> bool:
        if rule_id in self.SEED_RULE_IDS:
            return False
        rule = self.get_by_id(OptimizationRuleModel, rule_id)
        if rule is None:
            return False
        allowed = {"rule_name", "rule_type", "condition_sql", "threshold",
                   "suggestion", "severity", "enabled"}
        for k, v in kwargs.items():
            if k in allowed and v is not None:
                setattr(rule, k, v)
        return True

    def delete_rule(self, rule_id: int) -> bool:
        if rule_id in self.SEED_RULE_IDS:
            return False
        rule = self.get_by_id(OptimizationRuleModel, rule_id)
        if rule is None:
            return False
        self.delete(rule)
        return True

    def touch_last_triggered(self, rule_id: int) -> None:
        from datetime import datetime
        rule = self.get_by_id(OptimizationRuleModel, rule_id)
        if rule:
            rule.last_triggered = datetime.utcnow()
