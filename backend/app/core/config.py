import os
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env")


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    cors_origins: Tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )
    auth_enabled: bool = os.getenv("REGULAMIND_AUTH_ENABLED", "false").lower() == "true"
    viewer_api_key: str = os.getenv("REGULAMIND_VIEWER_API_KEY", "")
    analyst_api_key: str = os.getenv("REGULAMIND_ANALYST_API_KEY", "")
    admin_api_key: str = os.getenv("REGULAMIND_ADMIN_API_KEY", "")


settings = Settings()
