"""模型端点：去重名称和分布。"""

from fastapi import APIRouter, Depends

from src.api.dependencies import get_db
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.data.queries import get_distinct_models, get_model_distribution
from src.schemas import ModelDistributionItem

router = APIRouter()


@router.get("/models", response_model=list[str])
def api_models(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("models"))):
    return get_distinct_models(db)


@router.get("/models/distribution", response_model=list[ModelDistributionItem])
def api_model_distribution(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("models"))):
    df = get_model_distribution(db)
    if df.empty:
        return []
    return [ModelDistributionItem(**row) for row in df.to_dict("records")]
