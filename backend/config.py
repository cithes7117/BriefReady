"""Central configuration loaded from environment variables with safe defaults."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple


def _load_dotenv() -> None:
    """Lightweight .env loader without external dependencies."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


_load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "BriefReady — Project Brief Review"
    version: str = "2.0.0"
    team_name: str = "Team Cithes"
    host: str = os.getenv("BRIEFREADY_HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", os.getenv("BRIEFREADY_PORT", "8000")))
    max_input_chars: int = int(os.getenv("BRIEFREADY_MAX_INPUT_CHARS", "15000"))
    max_body_bytes: int = int(os.getenv("BRIEFREADY_MAX_BODY_BYTES", "65536"))
    rate_limit_requests: int = int(os.getenv("BRIEFREADY_RATE_LIMIT_REQUESTS", "60"))
    rate_limit_window_sec: int = int(os.getenv("BRIEFREADY_RATE_LIMIT_WINDOW_SEC", "60"))
    allowed_origins: Tuple[str, ...] = tuple(
        o.strip()
        for o in os.getenv(
            "BRIEFREADY_ALLOWED_ORIGINS",
            "http://127.0.0.1:8000,http://localhost:8000",
        ).split(",")
        if o.strip()
    )
    ai_provider: str = os.getenv("BRIEFREADY_AI_PROVIDER", "none").strip().lower()
    ai_api_key: str = os.getenv("BRIEFREADY_AI_API_KEY", "").strip()
    ai_model: str = os.getenv("BRIEFREADY_AI_MODEL", "").strip()
    debug: bool = os.getenv("BRIEFREADY_DEBUG", "false").lower() == "true"


settings = Settings()
