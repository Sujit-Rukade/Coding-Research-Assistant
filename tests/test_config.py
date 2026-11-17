import os
from unittest.mock import patch

from devtool_scout.config import get_settings


def test_settings_read_environment_values() -> None:
    get_settings.cache_clear()
    with patch.dict(
        os.environ,
        {
            "GEMINI_MODEL": "gemini-test-model",
            "LLM_PROVIDER": "google_genai",
            "DEVTOOL_SCOUT_OFFLINE": "true",
        },
    ):
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.gemini_model == "gemini-test-model"
        assert settings.llm_provider == "google_genai"
        assert settings.devtool_scout_offline is True
    get_settings.cache_clear()


def test_google_key_prefers_gemini_api_key() -> None:
    get_settings.cache_clear()
    with patch.dict(
        os.environ,
        {"GEMINI_API_KEY": "gemini-key", "GOOGLE_API_KEY": "google-key"},
    ):
        get_settings.cache_clear()
        assert get_settings().google_key == "gemini-key"
    get_settings.cache_clear()
