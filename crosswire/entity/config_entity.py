from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


class AppConfig(BaseConfig):
    name: str
    version: str
    environment: Literal["development", "testing", "production"]
    debug: bool


class PathsConfig(BaseConfig):
    replay_data: Path
    cache_dir: Path
    output_dir: Path
    artifacts_dir: Path
    logs_dir: Path


class NewsSections(BaseConfig):
    sports: list[str] = Field(min_length=1)
    entertainment: list[str] = Field(min_length=1)
    current_affairs: list[str] = Field(min_length=1)


class NewsConfig(BaseConfig):
    provider: Literal["guardian"]
    timeout_seconds: int = Field(gt=0)
    page_size: int = Field(ge=1, le=50)
    articles_per_section: int = Field(gt=0)
    minimum_article_length: int = Field(gt=0)
    sections: NewsSections


class LoggingConfig(BaseConfig):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    max_bytes: int = Field(gt=0)
    backup_count: int = Field(ge=1)


class ApplicationConfig(BaseConfig):
    app: AppConfig
    paths: PathsConfig
    news: NewsConfig
    logging: LoggingConfig


class CrosswordConfig(BaseConfig):
    grid_size: Literal[9]
    word_count: Literal[8]
    min_word_length: Literal[3]
    max_word_length: Literal[9]
    candidate_grids: int = Field(gt=0)


class SportsFanConfig(BaseConfig):
    miss_limit: Literal[3]


class EntertainmentFanConfig(BaseConfig):
    miss_limit: Literal[4]


class CurrentAffairsFanConfig(BaseConfig):
    miss_limit: Literal[6]


class PlayerConfig(BaseConfig):
    sports_fan: SportsFanConfig
    entertainment_fan: EntertainmentFanConfig
    current_affairs_fan: CurrentAffairsFanConfig


class BayesianConfig(BaseConfig):
    alpha: float = Field(gt=0)
    beta: float = Field(gt=0)


class ScoringConfig(BaseConfig):
    worst_persona_weight: float = Field(ge=0)
    source_diversity_weight: float = Field(ge=0)
    topic_diversity_weight: float = Field(ge=0)
    proper_noun_weight: float = Field(ge=0)


class LearningConfig(BaseConfig):
    training_rounds: Literal[5]
    evaluation_rounds: Literal[3]
    target_min: Literal[5]
    target_max: Literal[6]
    target_mean: float = Field(ge=5, le=6)
    bayesian: BayesianConfig
    scoring: ScoringConfig


class ParametersConfig(BaseConfig):
    crossword: CrosswordConfig
    player: PlayerConfig
    learning: LearningConfig


class EnvironmentSettings(BaseSettings):
    guardian_api_key: SecretStr | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
