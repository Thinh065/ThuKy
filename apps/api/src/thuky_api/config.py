"""Nạp cấu hình từ `.env` và biến môi trường cho `thuky-api` (0 phụ thuộc ngoài)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]


def load_dotenv(path: Path | None = None) -> None:
    """Đọc file `.env` đơn giản mà không ghi đè biến môi trường đã đặt sẵn."""
    env_file = path or (ROOT_DIR / ".env")
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


@dataclass(frozen=True)
class Settings:
    db_path: Path | None
    vault_secret: str
    api_token: str
    cors_origins: tuple[str, ...]
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    supabase_url: str
    supabase_service_key: str
    supabase_owner_id: str
    n8n_approve_webhook_url: str
    n8n_webhook_secret: str

    @classmethod
    def from_env(cls, *, load_file: bool = True, db_path_override: Path | None = None) -> Settings:
        if load_file:
            load_dotenv()

        raw_db = os.environ.get("THUKY_DB_PATH", "").strip()
        if db_path_override is not None:
            resolved_db: Path | None = db_path_override
        elif raw_db:
            p = Path(raw_db)
            resolved_db = p if p.is_absolute() else (ROOT_DIR / p)
        else:
            resolved_db = None

        raw_cors = os.environ.get(
            "THUKY_CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        )
        origins = tuple(o.strip() for o in raw_cors.split(",") if o.strip())

        return cls(
            db_path=resolved_db,
            vault_secret=os.environ.get("THUKY_VAULT_SECRET", "").strip(),
            api_token=os.environ.get("THUKY_API_TOKEN", "").strip(),
            cors_origins=origins,
            llm_base_url=os.environ.get("THUKY_LLM_BASE_URL", "").strip().rstrip("/"),
            llm_api_key=os.environ.get("THUKY_LLM_API_KEY", "").strip(),
            llm_model=os.environ.get("THUKY_LLM_MODEL", "").strip(),
            supabase_url=os.environ.get("THUKY_SUPABASE_URL", "").strip().rstrip("/"),
            supabase_service_key=os.environ.get("THUKY_SUPABASE_SERVICE_ROLE_KEY", "").strip(),
            supabase_owner_id=os.environ.get("THUKY_SUPABASE_OWNER_ID", "").strip(),
            n8n_approve_webhook_url=os.environ.get("THUKY_N8N_APPROVE_WEBHOOK_URL", "").strip(),
            n8n_webhook_secret=os.environ.get("THUKY_N8N_WEBHOOK_SECRET", "").strip(),
        )

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url)

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key and self.supabase_owner_id)

    @property
    def vault_encrypted(self) -> bool:
        return bool(self.vault_secret)

    @property
    def webhook_enabled(self) -> bool:
        return bool(self.n8n_approve_webhook_url)
