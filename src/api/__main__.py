"""运行 API 服务器：python -m src.api"""

import uvicorn

from src.analysis.settings_loader import load_settings


def main():
    settings = load_settings()
    api_cfg = settings.get("api", {})
    uvicorn.run(
        "src.api:create_app",
        host=api_cfg.get("host", "0.0.0.0"),
        port=api_cfg.get("port", 8000),
        reload=False,
        factory=True,
    )


if __name__ == "__main__":
    main()
