from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class NewsArticle(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    title: str = Field(min_length=5)
    url: HttpUrl
    published_date: date

    topic: Literal[
        "sports",
        "entertainment",
        "current_affairs",
        "other",
    ]

    body: str = Field(min_length=250)
    source: str = Field(min_length=2)
    language: Literal["en"] = "en"

    @field_validator("title", "body")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text cannot be empty")

        return value.strip()

    @property
    def word_count(self) -> int:
        return len(self.body.split())

    @property
    def character_count(self) -> int:
        return len(self.body)

    def to_engine_dict(self) -> dict:
        return self.model_dump(mode="json")
