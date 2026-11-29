from functools import lru_cache
import logging
from pathlib import Path
import tempfile
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

logger = logging.getLogger(__name__)

DEFAULT_DATABASE_URL = "sqlite:///./foundry.db"
DEFAULT_UPLOAD_DIR = Path("./uploads")


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Foundry Backend"
    app_version: str = "0.1.0"
    foundry_data_dir: Path | None = None
    database_url: str = "sqlite:///./foundry.db"
    cors_origins: str = "http://localhost:3000"
    max_resume_size_mb: int = 5
    upload_dir: Path = Path("./uploads")

    ai_provider: Literal["demo", "gemini"] = "demo"
    gemini_api_key: str | None = Field(default=None, repr=False)
    gemini_model: str = "gemini-3.1-flash-lite"
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 1
    demo_mode: bool = False
    data_mode: Literal["real", "demo", "test"] = "demo"

    discovery_provider: str = "demo"
    company_research_provider: str = "demo"
    funding_provider: str = "demo"
    hiring_signal_provider: str = "demo"
    founder_provider: str = "demo"
    provider_timeout_seconds: float = 15.0
    provider_max_retries: int = 1
    default_funding_window_days: int = 30
    http_user_agent: str = "FoundryResearchAgent/0.1 (research@foundry.local)"
    http_rate_limit_seconds: float = 0.25
    recentfunding_api_key: str | None = Field(default=None, repr=False)
    crunchbase_api_key: str | None = Field(default=None, repr=False)

    matching_scoring_version: str = "fit_v1"
    matching_ranking_version: str = "rank_v2"
    retrieval_default_limit: int = 12

    @field_validator("foundry_data_dir", mode="before")
    @classmethod
    def _normalize_data_dir(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _apply_foundry_data_dir(self) -> "Settings":
        """Derive default SQLite and upload paths from FOUNDRY_DATA_DIR unless explicitly customized.

        Precedence:
        1. Explicit non-default DATABASE_URL / UPLOAD_DIR always win.
        2. When FOUNDRY_DATA_DIR is set, default DATABASE_URL (sqlite:///./foundry.db)
           and default UPLOAD_DIR (./uploads) resolve under FOUNDRY_DATA_DIR.
        3. When FOUNDRY_DATA_DIR is unset, local defaults are preserved.
        """
        if self.foundry_data_dir is not None:
            if self.database_url == DEFAULT_DATABASE_URL:
                db_path = (self.foundry_data_dir / "foundry.db").as_posix()
                self.database_url = f"sqlite:///{db_path}"
            else:
                logger.info(
                    "FOUNDRY_DATA_DIR is set, but explicit custom DATABASE_URL takes precedence."
                )
            if self.upload_dir == DEFAULT_UPLOAD_DIR:
                self.upload_dir = self.foundry_data_dir / "uploads"
            else:
                logger.info(
                    "FOUNDRY_DATA_DIR is set, but explicit custom UPLOAD_DIR takes precedence."
                )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        return [origin for origin in origins if origin != "*"]

    @property
    def max_resume_size_bytes(self) -> int:
        return self.max_resume_size_mb * 1024 * 1024


def resolve_sqlite_db_path(database_url: str) -> Path | None:
    """Return the filesystem Path for a file-backed SQLite URL, or None for in-memory/non-SQLite."""
    if not database_url.startswith("sqlite") or ":memory:" in database_url:
        return None
    db_name = make_url(database_url).database
    if not db_name or db_name == ":memory:":
        return None
    return Path(db_name)


def _ensure_writable_directory(directory: Path) -> None:
    """Create directory if missing and verify it is writable without leaving residual files."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=directory,
            prefix=".foundry_write_check_",
            delete=True,
        ):
            pass
    except OSError as exc:
        raise RuntimeError(f"Configured storage directory '{directory}' is not writable: {exc}") from exc


def ensure_storage_directories(settings: Settings) -> None:
    """Create and validate configured persistent data, database parent, and upload directories."""
    checked: set[Path] = set()
    candidates: list[Path] = []
    if settings.foundry_data_dir is not None:
        candidates.append(settings.foundry_data_dir)
    db_path = resolve_sqlite_db_path(settings.database_url)
    if db_path is not None:
        candidates.append(db_path.parent)
    candidates.append(settings.upload_dir)

    for directory in candidates:
        resolved = directory.resolve()
        if resolved not in checked:
            _ensure_writable_directory(directory)
            checked.add(resolved)


@lru_cache
def get_settings() -> Settings:
    return Settings()
