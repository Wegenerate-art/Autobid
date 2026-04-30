import os
from dataclasses import dataclass
from functools import lru_cache


PRODUCTION_ENVIRONMENTS = {"production", "prod", "staging"}


def _truthy(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _split_csv(value: str | None, default: str = "") -> list[str]:
    raw_value = value if value is not None else default
    return [item.strip() for item in raw_value.split(",") if item.strip()]


@dataclass(frozen=True)
class RuntimeSettings:
    environment: str
    auto_create_db_schema: bool
    require_production_env: bool
    auth_required: bool
    database_url: str
    redis_url: str
    anthropic_api_key: str
    anthropic_base_url: str
    anthropic_default_model: str
    anthropic_parse_model: str
    anthropic_match_model: str
    anthropic_bid_model: str
    anthropic_filter_model: str
    clerk_secret_key: str
    clerk_jwks_url: str
    clerk_jwt_key: str
    clerk_jwt_issuer: str
    clerk_jwt_audience: str
    clerk_authorized_parties: list[str]
    cors_origins: list[str]
    dashboard_base_url: str
    resend_api_key: str
    digest_from_email: str
    digest_to_email: str
    bid_output_dir: str
    tender_document_dir: str
    repair_packet_dir: str
    master_clients_json: str
    audit_async_enabled: bool
    audit_retention_days: int


@lru_cache(maxsize=1)
def get_settings() -> RuntimeSettings:
    environment = os.getenv("ENVIRONMENT", os.getenv("APP_ENV", "development")).strip().lower()
    production_like = environment in PRODUCTION_ENVIRONMENTS
    clerk_frontend_api_url = os.getenv("CLERK_FRONTEND_API_URL", "").rstrip("/")
    default_jwks_url = f"{clerk_frontend_api_url}/.well-known/jwks.json" if clerk_frontend_api_url else ""
    return RuntimeSettings(
        environment=environment,
        auto_create_db_schema=_truthy(os.getenv("AUTO_CREATE_DB_SCHEMA"), default=not production_like),
        require_production_env=_truthy(os.getenv("REQUIRE_PRODUCTION_ENV"), default=False),
        auth_required=_truthy(os.getenv("AUTH_REQUIRED"), default=production_like),
        database_url=os.getenv("DATABASE_URL", ""),
        redis_url=os.getenv("REDIS_URL", ""),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        anthropic_base_url=os.getenv("ANTHROPIC_BASE_URL", "https://eu.api.anthropic.com").rstrip("/"),
        anthropic_default_model=os.getenv("ANTHROPIC_MODEL", os.getenv("ANTHROPIC_MATCH_MODEL", "claude-sonnet-4-6")),
        anthropic_parse_model=os.getenv("ANTHROPIC_PARSE_MODEL", os.getenv("ANTHROPIC_MODEL", "claude-opus-4-6")),
        anthropic_match_model=os.getenv("ANTHROPIC_MATCH_MODEL", os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")),
        anthropic_bid_model=os.getenv("ANTHROPIC_BID_MODEL", os.getenv("ANTHROPIC_MODEL", "claude-opus-4-6")),
        anthropic_filter_model=os.getenv("ANTHROPIC_FILTER_MODEL", os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5")),
        clerk_secret_key=os.getenv("CLERK_SECRET_KEY", ""),
        clerk_jwks_url=os.getenv("CLERK_JWKS_URL", default_jwks_url).rstrip("/"),
        clerk_jwt_key=os.getenv("CLERK_JWT_KEY", ""),
        clerk_jwt_issuer=os.getenv("CLERK_JWT_ISSUER", "").rstrip("/"),
        clerk_jwt_audience=os.getenv("CLERK_JWT_AUDIENCE", ""),
        clerk_authorized_parties=_split_csv(os.getenv("CLERK_AUTHORIZED_PARTIES")),
        cors_origins=_split_csv(os.getenv("CORS_ORIGINS"), "http://localhost:3000"),
        dashboard_base_url=os.getenv("DASHBOARD_BASE_URL", "http://localhost:3000").rstrip("/"),
        resend_api_key=os.getenv("RESEND_API_KEY", ""),
        digest_from_email=os.getenv("DIGEST_FROM_EMAIL", ""),
        digest_to_email=os.getenv("DIGEST_TO_EMAIL", ""),
        bid_output_dir=os.getenv("BID_OUTPUT_DIR", "/data/bids"),
        tender_document_dir=os.getenv("TENDER_DOCUMENT_DIR", "/data/tenders"),
        repair_packet_dir=os.getenv("REPAIR_PACKET_DIR", "/data/repair-packets"),
        master_clients_json=os.getenv("MASTER_CLIENTS_JSON", "[]"),
        audit_async_enabled=_truthy(os.getenv("AUDIT_ASYNC_ENABLED"), default=production_like),
        audit_retention_days=int(os.getenv("AUDIT_RETENTION_DAYS", "90")),
    )


def reset_settings_cache() -> None:
    get_settings.cache_clear()


def is_production_like(settings: RuntimeSettings | None = None) -> bool:
    active_settings = settings or get_settings()
    return active_settings.environment in PRODUCTION_ENVIRONMENTS


def get_cors_origins() -> list[str]:
    return get_settings().cors_origins


def validate_runtime_configuration(settings: RuntimeSettings | None = None) -> None:
    active_settings = settings or get_settings()
    if not (is_production_like(active_settings) or active_settings.require_production_env):
        return

    missing = []
    required_values = {
        "DATABASE_URL": active_settings.database_url,
        "REDIS_URL": active_settings.redis_url,
        "ANTHROPIC_API_KEY": active_settings.anthropic_api_key,
        "CLERK_SECRET_KEY": active_settings.clerk_secret_key,
        "CORS_ORIGINS": ",".join(active_settings.cors_origins),
        "DASHBOARD_BASE_URL": active_settings.dashboard_base_url,
        "BID_OUTPUT_DIR": active_settings.bid_output_dir,
        "TENDER_DOCUMENT_DIR": active_settings.tender_document_dir,
        "REPAIR_PACKET_DIR": active_settings.repair_packet_dir,
        "RESEND_API_KEY": active_settings.resend_api_key,
        "DIGEST_FROM_EMAIL": active_settings.digest_from_email,
        "DIGEST_TO_EMAIL": active_settings.digest_to_email,
    }
    for name, value in required_values.items():
        if not value:
            missing.append(name)

    errors = []
    if missing:
        errors.append("missing required values: " + ", ".join(sorted(missing)))
    if "*" in active_settings.cors_origins:
        errors.append("CORS_ORIGINS must not contain '*' in production")
    if any("localhost" in origin or "127.0.0.1" in origin for origin in active_settings.cors_origins):
        errors.append("CORS_ORIGINS must use customer HTTPS origins in production")
    if "localhost" in active_settings.dashboard_base_url or "127.0.0.1" in active_settings.dashboard_base_url:
        errors.append("DASHBOARD_BASE_URL must use the customer HTTPS dashboard URL in production")
    if active_settings.database_url.startswith("postgresql://autobid_user:autobid_pass@"):
        errors.append("DATABASE_URL must not use the local default database credentials in production")
    if not active_settings.anthropic_base_url.startswith("https://eu.api.anthropic.com"):
        errors.append("ANTHROPIC_BASE_URL must point at the Anthropic EU endpoint in production")
    if active_settings.auto_create_db_schema:
        errors.append("AUTO_CREATE_DB_SCHEMA must be false in production; use Alembic migrations")
    if not active_settings.auth_required:
        errors.append("AUTH_REQUIRED must be true in production")
    if not (active_settings.clerk_jwt_key or active_settings.clerk_jwks_url):
        errors.append("CLERK_JWT_KEY or CLERK_JWKS_URL is required for backend JWT verification")
    if not active_settings.clerk_authorized_parties:
        errors.append("CLERK_AUTHORIZED_PARTIES must list the allowed dashboard origins in production")

    if errors:
        raise RuntimeError("Production configuration is incomplete: " + "; ".join(errors))
