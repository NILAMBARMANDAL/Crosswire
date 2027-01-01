import pytest
from pydantic import ValidationError

from crosswire.config.configuration import ConfigurationManager
from crosswire.entity.config_entity import (
    BayesianConfig,
    CrosswordConfig,
    EnvironmentSettings,
)
from crosswire.utils.exceptions import ConfigurationError


@pytest.fixture
def manager():
    return ConfigurationManager()


def test_application_name(manager):
    assert manager.get_config().app.name == "Crosswire"


def test_application_environment(manager):
    assert manager.get_config().app.environment == "development"


def test_grid_configuration(manager):
    crossword = manager.get_params().crossword

    assert crossword.grid_size == 9
    assert crossword.word_count == 8
    assert crossword.min_word_length == 3
    assert crossword.max_word_length == 9


def test_candidate_grid_count(manager):
    assert manager.get_params().crossword.candidate_grids > 0


def test_player_miss_limits(manager):
    player = manager.get_params().player

    assert player.sports_fan.miss_limit == 3
    assert player.entertainment_fan.miss_limit == 4
    assert player.current_affairs_fan.miss_limit == 6


def test_learning_rounds(manager):
    learning = manager.get_params().learning

    assert learning.training_rounds == 5
    assert learning.evaluation_rounds == 3


def test_learning_target(manager):
    learning = manager.get_params().learning

    assert learning.target_min == 5
    assert learning.target_max == 6
    assert 5 <= learning.target_mean <= 6


def test_bayesian_parameters(manager):
    bayesian = manager.get_params().learning.bayesian

    assert bayesian.alpha > 0
    assert bayesian.beta > 0


def test_news_configuration(manager):
    news = manager.get_config().news

    assert news.provider == "guardian"
    assert news.timeout_seconds > 0
    assert news.page_size > 0


def test_logging_configuration(manager):
    logging_config = manager.get_config().logging

    assert logging_config.level == "INFO"
    assert logging_config.max_bytes > 0
    assert logging_config.backup_count >= 1


def test_invalid_grid_size():
    with pytest.raises(ValidationError):
        CrosswordConfig(
            grid_size=10,
            word_count=8,
            min_word_length=3,
            max_word_length=9,
            candidate_grids=100,
        )


def test_invalid_bayesian_parameters():
    with pytest.raises(ValidationError):
        BayesianConfig(alpha=-1, beta=1)


def test_missing_configuration_file(tmp_path):
    with pytest.raises(ConfigurationError):
        ConfigurationManager(config_path=tmp_path / "missing.yaml")


def test_invalid_yaml_file(tmp_path):
    invalid_file = tmp_path / "invalid.yaml"

    invalid_file.write_text(
        "app: [invalid",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        ConfigurationManager(config_path=invalid_file)


def test_empty_yaml_file(tmp_path):
    empty_file = tmp_path / "empty.yaml"
    empty_file.write_text("", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        ConfigurationManager(config_path=empty_file)


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        BayesianConfig(
            alpha=1,
            beta=1,
            unexpected_parameter=10,
        )


def test_secret_masking():
    settings = EnvironmentSettings(guardian_api_key="dummy-secret-key")

    assert "dummy-secret-key" not in repr(settings)
