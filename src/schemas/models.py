"""模型统计 Pydantic 模型。"""

from pydantic import BaseModel, Field


class ModelDistributionItem(BaseModel):
    """Count and total cost broken down by model."""

    model: str = Field(..., description="Model identifier")
    count: int = Field(0, ge=0, description="Number of sessions using this model")
    total_cost: float = Field(0.0, ge=0, description="Aggregate cost in RMB")
