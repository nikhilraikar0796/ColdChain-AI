from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Central application configuration."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "ColdChain-AI"
    app_env: str = "development"
    log_level: str = "INFO"

    # Groq
    groq_api_key: SecretStr = Field(
        default=SecretStr("")
    )
    groq_model: str = "openai/gpt-oss-120b"
    groq_temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
    )
    groq_max_tokens: int = Field(
        default=2048,
        ge=256,
        le=8192,
    )

    # SQL Server
    db_host: str = "127.0.0.1"
    db_port: int = 1433
    db_name: str = "ColdChainDB"
    db_user: str = "coldchain_agent_login"
    db_password: SecretStr = Field(
        default=SecretStr("")
    )
    db_driver: str = "ODBC Driver 18 for SQL Server"
    db_trust_server_certificate: bool = True

    # Local embeddings
    embedding_model: str = (
        "sentence-transformers/all-MiniLM-L6-v2"
    )
    vector_store_path: Path = Path(PROJECT_ROOT / "data" / "vector_store")

    @property
    def database_connection_string(self) -> str:
        """Build an ODBC connection string safely."""

        password = self.db_password.get_secret_value()

        escaped_password = password.replace("}", "}}")

        return (
            f"DRIVER={{{self.db_driver}}};"
            f"SERVER=tcp:{self.db_host},{self.db_port};"
            f"DATABASE={self.db_name};"
            f"UID={self.db_user};"
            f"PWD={{{escaped_password}}};"
            "Encrypt=yes;"
            f"TrustServerCertificate="
            f"{'yes' if self.db_trust_server_certificate else 'no'};"
            "Connection Timeout=15;"
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()
