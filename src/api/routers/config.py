"""配置端点：合并后的设置，敏感信息已脱敏。"""

from fastapi import APIRouter, Depends

from src.analysis.settings_loader import load_settings
from src.api.dependencies import get_current_user
from src.core.cache import get_cache_manager
from src.core.rate_limiter import rate_limit
from src.utils.config_utils import redact_secrets

router = APIRouter()


@router.get("/config")
def api_config(current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("config"))):
    return get_cache_manager().get_or_set(
        "config:settings", lambda: redact_secrets(load_settings()), ttl=300,
    )
