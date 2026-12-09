
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _build_postgres_connection_string(
    host: str,
    port: int,
    database: str,
    username: str,
    password: str,
) -> str:
    """Build a safely URL-encoded PostgreSQL connection string."""

    user = quote(username, safe="")
    encoded_password = quote(password, safe="")
    encoded_database = quote(database, safe="")

    return (
        f"postgresql://{user}:{encoded_password}"
        f"@{host}:{port}/{encoded_database}"
    )


class Settings(BaseSettings):
    """Central application configuration."""

    model_config = SettingsConfigDict(
        env_file=[
            PROJECT_ROOT / ".env",
            PROJECT_ROOT / ".env.postgres",
        ],
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "ColdChain-AI"
    app_env: str = "development"
    log_level: str = "INFO"

    # Groq
    groq_api_key: SecretStr = Field(default=SecretStr(""))
    groq_model: str = "openai/gpt-oss-120b"
    groq_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    groq_max_tokens: int = Field(default=2048, ge=256, le=8192)

    # SQL Server
    db_host: str = "127.0.0.1"
    db_port: int = 1433
    db_name: str = "ColdChainDB"
    db_user: str = "coldchain_agent_login"
    db_password: SecretStr = Field(default=SecretStr(""))
    db_driver: str = "ODBC Driver 18 for SQL Server"
    db_trust_server_certificate: bool = True

    # PostgreSQL - Existing administrative/bootstrap connection.
    # Retained temporarily for existing scripts and compatibility.
    checkpoint_db_host: str = "127.0.0.1"
    checkpoint_db_port: int = Field(default=55432, ge=1, le=65535)
    checkpoint_db_name: str = Field(
        default="coldchain_checkpoints",
        validation_alias="POSTGRES_DB",
    )
    checkpoint_db_user: str = Field(
        default="coldchain_checkpoint",
        validation_alias="POSTGRES_USER",
    )
    checkpoint_db_password: SecretStr = Field(
        default=SecretStr(""),
        validation_alias="POSTGRES_PASSWORD",
    )

    # Keycloak - API authentication
    keycloak_issuer: str = (
        "http://127.0.0.1:8080/realms/coldchain-ai"
    )
    keycloak_audience: str = "coldchain-api"
    keycloak_jwks_url: str = (
        "http://127.0.0.1:8080/realms/coldchain-ai/"
        "protocol/openid-connect/certs"
    )
    keycloak_algorithm: str = "RS256"

    @property
    def checkpoint_database_connection_string(self) -> str:
        """Existing administrative connection; retained for compatibility."""

        return _build_postgres_connection_string(
            host=self.checkpoint_db_host,
            port=self.checkpoint_db_port,
            database=self.checkpoint_db_name,
            username=self.checkpoint_db_user,
            password=self.checkpoint_db_password.get_secret_value(),
        )

    # Local embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    vector_store_path: Path = Path(
        PROJECT_ROOT / "data" / "vector_store"
    )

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


class PostgresRuntimeSettings(BaseSettings):
    """Restricted PostgreSQL credentials used by the API runtime."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env.runtime",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_prefix="CHECKPOINT_RUNTIME_",
    )

    host: str = "127.0.0.1"
    port: int = Field(default=55432, ge=1, le=65535)
    database: str = "coldchain_checkpoints"
    user: str = "coldchain_runtime"
    password: SecretStr = Field(default=SecretStr(""))

    @property
    def connection_string(self) -> str:
        return _build_postgres_connection_string(
            host=self.host,
            port=self.port,
            database=self.database,
            username=self.user,
            password=self.password.get_secret_value(),
        )


class PostgresMigrationSettings(BaseSettings):
    """Separate PostgreSQL credentials used only by migrations."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env.migrations",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_prefix="CHECKPOINT_MIGRATION_",
    )

    host: str = "127.0.0.1"
    port: int = Field(default=55432, ge=1, le=65535)
    database: str = "coldchain_checkpoints"
    user: str = "coldchain_migrator"
    password: SecretStr = Field(default=SecretStr(""))

    @property
    def connection_string(self) -> str:
        return _build_postgres_connection_string(
            host=self.host,
            port=self.port,
            database=self.database,
            username=self.user,
            password=self.password.get_secret_value(),
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()


@lru_cache
def get_postgres_runtime_settings() -> PostgresRuntimeSettings:
    """Return cached API runtime PostgreSQL settings."""

    return PostgresRuntimeSettings()


@lru_cache
def get_postgres_migration_settings() -> PostgresMigrationSettings:
    """Return cached migration-only PostgreSQL settings."""

    return PostgresMigrationSettings()



class AuthBrokerSettings(BaseSettings):
    """Secure configuration for the Keycloak authentication broker."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env.auth",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    keycloak_client_id: str = Field(
        default="coldchain-frontend",
        min_length=1,
    )
    keycloak_client_secret: SecretStr
    auth_encryption_key_hex: SecretStr
    auth_broker_frontend_url: str = "http://127.0.0.1:8501"
    auth_broker_redirect_uri: str


    @field_validator("keycloak_client_secret")
    @classmethod
    def validate_client_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Keycloak client secret cannot be empty.")
        return value

    @field_validator("auth_encryption_key_hex")
    @classmethod
    def validate_encryption_key(cls, value: SecretStr) -> SecretStr:
        try:
            key = bytes.fromhex(value.get_secret_value())
        except ValueError:
            raise ValueError(
                "Authentication encryption key must be hexadecimal."
            ) from None

        if len(key) != 32:
            raise ValueError(
                "Authentication encryption key must be exactly 32 bytes."
            )

        return value

    @field_validator("auth_broker_redirect_uri")
    @classmethod
    def validate_redirect_uri(cls, value: str) -> str:
        expected = "http://127.0.0.1:8000/auth/callback"

        if value != expected:
            raise ValueError(
                "Authentication broker redirect URI is invalid."
            )

        return value


    @field_validator("auth_broker_frontend_url")
    @classmethod
    def validate_frontend_url(cls, value: str) -> str:
        expected = "http://127.0.0.1:8501"

        if value != expected:
            raise ValueError(
                "Authentication broker frontend URL is invalid."
            )

        return value


    @property
    def encryption_key_bytes(self) -> bytes:
        return bytes.fromhex(
            self.auth_encryption_key_hex.get_secret_value()
        )

@lru_cache
def get_auth_broker_settings() -> AuthBrokerSettings:
    """Return cached authentication broker settings."""

    return AuthBrokerSettings()
