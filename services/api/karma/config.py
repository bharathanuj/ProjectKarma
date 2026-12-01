from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = 'postgresql+psycopg://karma:karma@postgres:5432/karma'
    redis_url: str = 'redis://redis:6379/0'
    storage_mode: str = 's3'
    storage_dir: str = '/data/objects'
    s3_endpoint: str = 'http://minio:9000'
    s3_access_key: str = 'karma-local'
    s3_secret_key: str = 'local-development-change-me'
    s3_bucket: str = 'karma-private'
    s3_region: str | None = None
    bootstrap_email: str = 'admin@karma.local'
    bootstrap_password: str = ''
    public_origin: str = 'http://localhost:8080'
    cookie_secure: bool = False
    task_mode: str = 'celery'
    knowledge_local_worker: bool = False
    knowledge_ocr_languages: str = 'eng+hin+mar'
    login_rate_limit_enabled: bool = False
    llm_base_url: str = ''
    llm_api_key: str = ''
    llm_model: str = ''
    llm_enabled: bool = False
    embeddings_enabled: bool = False
    embedding_model: str = ""
    max_upload_mb: int = 50
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

settings = Settings()
