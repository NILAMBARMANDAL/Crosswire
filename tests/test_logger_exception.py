import logging
from logging.handlers import RotatingFileHandler

import pytest

from crosswire.utils.exceptions import (
    CandidateExtractionError,
    ClueGenerationError,
    ConfigurationError,
    CrosswireError,
    EvaluationError,
    GridGenerationError,
    LearningError,
    NewsFetchError,
    NewsValidationError,
    PlayerError,
    PuzzleValidationError,
    ReportGenerationError,
)
from crosswire.utils.logger import get_logger


def test_logger_creation():
    logger = get_logger("test_creation")
    assert isinstance(logger, logging.Logger)


def test_logger_level():
    logger = get_logger("test_level")
    assert logger.level == logging.INFO


def test_logger_duplicate_handlers():
    logger = get_logger("test_duplicate")
    initial_count = len(logger.handlers)

    get_logger("test_duplicate")

    assert len(logger.handlers) == initial_count


def test_rotating_file_handler():
    logger = get_logger("test_rotation")

    assert any(isinstance(handler, RotatingFileHandler) for handler in logger.handlers)


def test_logger_propagation():
    logger = get_logger("test_propagation")
    assert logger.propagate is False


@pytest.mark.parametrize(
    "exception_class",
    [
        ConfigurationError,
        NewsFetchError,
        NewsValidationError,
        CandidateExtractionError,
        ClueGenerationError,
        GridGenerationError,
        PuzzleValidationError,
        PlayerError,
        LearningError,
        EvaluationError,
        ReportGenerationError,
    ],
)
def test_exception_inheritance(exception_class):
    assert issubclass(exception_class, CrosswireError)


def test_exception_message():
    with pytest.raises(NewsFetchError, match="API failed"):
        raise NewsFetchError("API failed")


def test_base_exception_catches_child():
    with pytest.raises(CrosswireError):
        raise GridGenerationError("Invalid grid")
