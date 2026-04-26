from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8000

    storage_dir: Path = Path("storage")
    metadata_db_url: str = "sqlite:///./storage/metadata.db"

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    smtp_from: str = "reports@localhost"

    timezone: str = "UTC"

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def outputs_dir(self) -> Path:
        return self.storage_dir / "outputs"

    @property
    def templates_dir(self) -> Path:
        return self.storage_dir / "templates"


settings = Settings()
for d in (settings.uploads_dir, settings.outputs_dir, settings.templates_dir):
    d.mkdir(parents=True, exist_ok=True)
