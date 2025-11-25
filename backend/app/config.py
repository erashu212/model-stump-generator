"""Application configuration"""
from typing import List, Tuple, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings"""
    
    # Database & Redis
    database_url: str = Field(..., validation_alias="DATABASE_URL")
    redis_url: str = Field(..., validation_alias="REDIS_URL")
    
    # AI Model API Keys
    gemini_api_key: str = Field(default="", validation_alias="GEMINI_API_KEY")
    anthropic_api_key: str = Field(default="", validation_alias="ANTHROPIC_API_KEY")
    
    # Problem Storage
    problems_base_path: str = Field(..., validation_alias="PROBLEMS_BASE_PATH")
    username: str = Field(..., validation_alias="USERNAME")
    
    # Problem Generator Models (models that CREATE problems)
    gemini_model: str = Field(
        default="gemini-2.0-flash-exp",
        validation_alias="GEMINI_MODEL"
    )
    claude_model: str = Field(
        default="claude-opus-4-20250514",
        validation_alias="CLAUDE_MODEL"
    )
    
    # Validator Models (models we want to STUMP - comma-separated)
    validator_models: str = Field(
        default="claude-sonnet-3-7-20250219",
        validation_alias="VALIDATOR_MODELS"
    )
    
    # Legacy single-model setting (for backward compatibility)
    problem_generator: str = Field(
        default="gemini",
        validation_alias="PROBLEM_GENERATOR"
    )
    
    # Celery settings
    celery_broker_url: Optional[str] = Field(
        default=None,
        validation_alias="CELERY_BROKER_URL"
    )
    celery_result_backend: Optional[str] = Field(
        default=None,
        validation_alias="CELERY_RESULT_BACKEND"
    )
    celery_worker_concurrency: int = Field(
        default=10,
        validation_alias="CELERY_WORKER_CONCURRENCY"
    )
    
    # Test execution settings
    test_timeout_seconds: int = Field(
        default=30,
        validation_alias="TEST_TIMEOUT_SECONDS"
    )
    max_retries: int = Field(
        default=3,
        validation_alias="MAX_RETRIES"
    )
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignore extra fields in .env
    )
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Set Celery URLs from Redis URL if not explicitly provided
        if not self.celery_broker_url:
            self.celery_broker_url = self.redis_url
        if not self.celery_result_backend:
            self.celery_result_backend = self.redis_url
    
    def get_generator_models(self) -> List[Tuple[str, str]]:
        """
        Get list of (provider, model) tuples for problem generation.
        
        Returns:
            List of (provider, model_name) tuples
        """
        return [
            ("gemini", self.gemini_model),
            ("claude", self.claude_model)
        ]
    
    def get_validator_models(self) -> List[str]:
        """
        Parse VALIDATOR_MODELS into list of model names.
        
        Returns:
            List of model names
        """
        return [m.strip() for m in self.validator_models.split(",") if m.strip()]


settings = Settings()

