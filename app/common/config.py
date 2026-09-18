"""全局配置：唯一环境变量出口"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KB_CR_", env_file=".env", extra="ignore")

    poll_interval: int = 300  # 秒，--watch 轮询间隔
    ai_authors: str = "ai-bot,ai-bot@users.noreply.github.com"  # AI 作者标识，逗号分隔
    repos: str = ""  # 待监视仓库，逗号分隔（切片2）
    data_dir: str = "./data"

    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
