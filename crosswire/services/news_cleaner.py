import re
import unicodedata

from langdetect import DetectorFactory, detect
from langdetect.lang_detect_exception import LangDetectException

from crosswire.utils.logger import get_logger

DetectorFactory.seed = 42

logger = get_logger(__name__)


class NewsCleaner:
    @staticmethod
    def normalize_text(text: str) -> str:
        text = unicodedata.normalize("NFKC", text)
        text = re.sub(r"\s+", " ", text)

        return text.strip()

    @classmethod
    def clean_paragraphs(
        cls,
        paragraphs: list[str],
        min_length: int = 20,
    ) -> list[str]:
        cleaned = []
        seen = set()

        for paragraph in paragraphs:
            text = cls.normalize_text(paragraph)

            if len(text) < min_length:
                continue

            key = text.casefold()

            if key in seen:
                continue

            seen.add(key)
            cleaned.append(text)

        return cleaned

    @staticmethod
    def detect_language(text: str) -> str:
        if not text.strip():
            return "unknown"

        try:
            return detect(text[:5000])

        except LangDetectException:
            logger.warning("Unable to detect article language")
            return "unknown"

    @classmethod
    def is_english(cls, text: str) -> bool:
        return cls.detect_language(text) == "en"

    @classmethod
    def build_article_body(
        cls,
        paragraphs: list[str],
    ) -> str:
        cleaned = cls.clean_paragraphs(paragraphs)

        return "\n".join(cleaned)
