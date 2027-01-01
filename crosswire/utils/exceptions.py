class CrosswireError(Exception):
    """Base exception for the Crosswire application."""


class ConfigurationError(CrosswireError):
    """Invalid application configuration."""


class NewsFetchError(CrosswireError):
    """Failure while retrieving news articles."""


class NewsValidationError(CrosswireError):
    """Invalid or insufficient news data."""


class CandidateExtractionError(CrosswireError):
    """Failure during candidate answer extraction."""


class ClueGenerationError(CrosswireError):
    """Failure during crossword clue generation."""


class GridGenerationError(CrosswireError):
    """Failure to construct a valid crossword grid."""


class PuzzleValidationError(CrosswireError):
    """Generated puzzle violates crossword constraints."""


class PlayerError(CrosswireError):
    """Failure during player simulation."""


class LearningError(CrosswireError):
    """Failure during creator policy updates."""


class EvaluationError(CrosswireError):
    """Failure during experiment evaluation."""


class ReportGenerationError(CrosswireError):
    """Failure during report generation."""
