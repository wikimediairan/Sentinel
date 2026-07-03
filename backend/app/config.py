from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    wikimedia_oauth_client_id: str = ""
    wikimedia_oauth_client_secret: str = ""
    wikimedia_oauth_redirect_uri: str = "http://localhost:8000/api/auth/oauth/callback"

    secret_key: str = "change-me"
    token_encryption_key: str = ""
    initial_admin_username: str = ""
    default_wiki_url: str = "https://fa.wikipedia.org"
    supported_wikis: str = "https://en.wikipedia.org,https://commons.wikimedia.org"
    user_agent: str = "Sentinel/0.1 (dev; contact@localhost)"

    database_url: str = "mysql+aiomysql://sentinel:sentinel@localhost:3306/sentinel"
    # ToolsDB closes idle connections; recycle pooled connections before that happens.
    db_pool_recycle_seconds: int = 180
    redis_url: str = "redis://localhost:6379/0"
    redis_key_prefix: str = "sentinel:"

    frontend_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:5173,http://localhost:8000"

    session_ttl_seconds: int = 86400 * 7
    feed_poller_enabled: bool = True
    feed_poll_interval_seconds: int = 60
    eventstreams_enabled: bool = False
    eventstreams_url: str = "https://stream.wikimedia.org/v2/stream/recentchange"
    oauth_authorize_url: str = "https://meta.wikimedia.org/w/rest.php/oauth2/authorize"
    oauth_token_url: str = "https://meta.wikimedia.org/w/rest.php/oauth2/access_token"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def supported_wiki_list(self) -> list[str]:
        return [w.strip().rstrip("/") for w in self.supported_wikis.split(",") if w.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()