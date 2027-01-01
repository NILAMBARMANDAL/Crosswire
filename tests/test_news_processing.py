from datetime import date

import pytest
from pydantic import ValidationError

from crosswire.entity.news_entity import NewsArticle
from crosswire.services.news_cleaner import NewsCleaner


@pytest.fixture
def cleaner():
    return NewsCleaner()


@pytest.fixture
def article_data():
    return {
        "title": "India hosts national sporting event",
        "url": "https://example.com/sports",
        "published_date": "2026-12-20",
        "topic": "sports",
        "body": (
            "India hosted a national sporting event involving "
            "athletes from several states across the country. "
        )
        * 5,
        "source": "Test",
        "language": "en",
    }


def test_text_normalization(cleaner):
    text = "India    won   the    match."

    assert cleaner.normalize_text(text) == "India won the match."


def test_whitespace_removal(cleaner):
    text = "  India\nwon\t the match.  "

    assert cleaner.normalize_text(text) == "India won the match."


def test_unicode_normalization(cleaner):
    text = "ＡＢＣ"

    assert cleaner.normalize_text(text) == "ABC"


def test_duplicate_removal(cleaner):
    paragraphs = [
        "India won the international tournament.",
        "India won the international tournament.",
        "England finished in second position.",
    ]

    result = cleaner.clean_paragraphs(paragraphs)

    assert len(result) == 2


def test_case_insensitive_duplicates(cleaner):
    paragraphs = [
        "India won the international tournament.",
        "INDIA WON THE INTERNATIONAL TOURNAMENT.",
    ]

    assert len(cleaner.clean_paragraphs(paragraphs)) == 1


def test_short_paragraph_removal(cleaner):
    paragraphs = [
        "Home",
        "Contact",
        "India hosted the national sporting event.",
    ]

    assert len(cleaner.clean_paragraphs(paragraphs)) == 1


def test_empty_paragraphs(cleaner):
    assert cleaner.clean_paragraphs([]) == []


def test_english_detection(cleaner):
    text = (
        "The national football team secured an important victory "
        "during the international championship held yesterday."
    )

    assert cleaner.is_english(text)


def test_non_english_detection(cleaner):
    text = "ভারতীয় ক্রিকেট দল আন্তর্জাতিক প্রতিযোগিতায় অসাধারণ সাফল্য অর্জন করেছে।"

    assert not cleaner.is_english(text)


def test_unknown_language(cleaner):
    assert cleaner.detect_language("") == "unknown"


def test_article_body_generation(cleaner):
    paragraphs = [
        "India won the international tournament.",
        "England finished in second position.",
    ]

    body = cleaner.build_article_body(paragraphs)

    assert body == "\n".join(paragraphs)


def test_valid_article(article_data):
    article = NewsArticle(**article_data)

    assert article.topic == "sports"
    assert article.language == "en"


def test_publication_date(article_data):
    article = NewsArticle(**article_data)

    assert article.published_date == date(2026, 12, 20)


def test_invalid_article_url(article_data):
    article_data["url"] = "invalid-url"

    with pytest.raises(ValidationError):
        NewsArticle(**article_data)


def test_invalid_topic(article_data):
    article_data["topic"] = "unknown"

    with pytest.raises(ValidationError):
        NewsArticle(**article_data)


def test_short_article(article_data):
    article_data["body"] = "Too short"

    with pytest.raises(ValidationError):
        NewsArticle(**article_data)


def test_invalid_language(article_data):
    article_data["language"] = "mr"

    with pytest.raises(ValidationError):
        NewsArticle(**article_data)


def test_article_word_count(article_data):
    article = NewsArticle(**article_data)

    assert article.word_count == len(article.body.split())


def test_article_character_count(article_data):
    article = NewsArticle(**article_data)

    assert article.character_count == len(article.body)


def test_engine_serialization(article_data):
    article = NewsArticle(**article_data)

    result = article.to_engine_dict()

    assert isinstance(result, dict)
    assert isinstance(result["url"], str)
    assert result["published_date"] == "2026-12-20"
