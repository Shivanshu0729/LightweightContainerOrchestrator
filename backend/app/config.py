from typing import Dict
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./orchestrator.db"
    HEALTH_CHECK_INTERVAL: int = 5
    MAX_RESTART_ATTEMPTS: int = 5
    RESTART_BACKOFF_BASE: int = 5
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8088
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    ANSIBLE_RUNNER_CONTAINER: str = "lightweight-orchestrator-ansible-runner"
    ANSIBLE_TIMEOUT_SECONDS: int = Field(default=600, gt=0)
    NAGIOS_STATUS_FILE: str = "/var/lib/nagios4/status.dat"
    NAGIOS_STATUS_MAX_AGE_SECONDS: int = Field(default=120, gt=0)
    NAGIOS_RECOVERY_MAP: Dict[str, str] = Field(default_factory=dict)
    NAGIOS_RECOVERY_COOLDOWN_SECONDS: int = Field(default=300, ge=1)
    NAGIOS_RECOVERY_MAX_ATTEMPTS_PER_HOUR: int = Field(default=3, ge=1)
    NAGIOS_RECOVERY_VERIFY_TIMEOUT_SECONDS: int = Field(default=30, gt=0)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

settings = Settings()
