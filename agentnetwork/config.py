from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://agentapi@localhost:5432/agentnetwork"
    storage_root: Path = Path("./storage")
    allow_demo_auth: bool = False
    demo_auth_token: str = ""  # Required for demo auth across Docker bridge
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    llm_mode: str = "SIMULATOR"  # LIVE_GROQ only when explicitly selected
    max_upload_bytes: int = 5 * 1024 * 1024
    max_csv_rows: int = 20000
    worker_lease_seconds: int = 120
    worker_poll_seconds: float = 1.0
    provider_min_interval_seconds: float = 1.2
    max_model_attempts: int = 3
    demo_seed: bool = False

    def validate_deployment(self) -> None:
        if self.app_env not in ("development", "test", "production"):
            raise ValueError("Unknown APP_ENV")
        if self.demo_auth_token and len(self.demo_auth_token) < 24:
            raise ValueError("DEMO_AUTH_TOKEN must contain at least 24 characters")
        if self.app_env == "production":
            if self.allow_demo_auth or self.demo_seed:
                raise ValueError("Production forbids demo auth and fictional fixture seeding")
            if not (self.oidc_issuer and self.oidc_audience and self.oidc_jwks_url):
                raise ValueError("Production requires OIDC issuer, audience and JWKS URL")
            if self.storage_root.is_relative_to(Path("/tmp")):
                raise ValueError("Production storage must be durable")
        if self.llm_mode not in ("SIMULATOR", "LIVE_GROQ"):
            raise ValueError("Unknown LLM_MODE")
        if self.llm_mode == "LIVE_GROQ" and not self.groq_api_key:
            raise ValueError("LIVE_GROQ requires a GROQ_API_KEY")


@lru_cache
def get_settings() -> Settings:
    return Settings()
