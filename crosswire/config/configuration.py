from pathlib import Path

import yaml
from pydantic import ValidationError

from crosswire.entity.config_entity import (
    ApplicationConfig,
    EnvironmentSettings,
    ParametersConfig,
)
from crosswire.utils.exceptions import ConfigurationError
from crosswire.utils.logger import get_logger

logger = get_logger(__name__)


class ConfigurationManager:
    def __init__(
        self,
        config_path: Path = Path("config/config.yaml"),
        params_path: Path = Path("config/params.yaml"),
    ):
        self.config_path = Path(config_path)
        self.params_path = Path(params_path)

        self.config = self._load_application_config()
        self.params = self._load_parameters()
        self.settings = EnvironmentSettings()

        logger.info("Configuration loaded successfully")

    @staticmethod
    def _read_yaml(path: Path) -> dict:
        try:
            with path.open("r", encoding="utf-8") as file:
                content = yaml.safe_load(file)

            if not isinstance(content, dict):
                raise ConfigurationError(f"Expected a YAML mapping in {path}")

            return content

        except FileNotFoundError as error:
            raise ConfigurationError(f"Configuration file not found: {path}") from error

        except (yaml.YAMLError, OSError) as error:
            raise ConfigurationError(f"Unable to read configuration: {path}") from error

    def _load_application_config(self) -> ApplicationConfig:
        try:
            data = self._read_yaml(self.config_path)

            return ApplicationConfig.model_validate(data)

        except ValidationError as error:
            raise ConfigurationError(f"Invalid application configuration: {error}") from error

    def _load_parameters(self) -> ParametersConfig:
        try:
            data = self._read_yaml(self.params_path)

            return ParametersConfig.model_validate(data)

        except ValidationError as error:
            raise ConfigurationError(f"Invalid algorithm parameters: {error}") from error

    def get_config(self) -> ApplicationConfig:
        return self.config

    def get_params(self) -> ParametersConfig:
        return self.params

    def get_settings(self) -> EnvironmentSettings:
        return self.settings
