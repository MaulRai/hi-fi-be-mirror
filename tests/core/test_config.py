import importlib
import sys
from unittest.mock import MagicMock


def _import_fresh_config(monkeypatch, *, api_key=None, model_name=None):
    if api_key is None:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GEMINI_API_KEY", api_key)

    if model_name is None:
        monkeypatch.delenv("GEMINI_MODEL_NAME", raising=False)
    else:
        monkeypatch.setenv("GEMINI_MODEL_NAME", model_name)

    sys.modules.pop("core.config", None)
    return importlib.import_module("core.config")


def test_config_warns_when_api_key_missing(monkeypatch):
    mock_load_dotenv = MagicMock()
    mock_configure = MagicMock()
    mock_print = MagicMock()

    monkeypatch.setattr("dotenv.load_dotenv", mock_load_dotenv)
    monkeypatch.setattr("google.generativeai.configure", mock_configure)
    monkeypatch.setattr("builtins.print", mock_print)

    module = _import_fresh_config(monkeypatch, api_key=None, model_name=None)

    assert module.GEMINI_API_KEY is None
    assert module.GEMINI_MODEL_NAME == "gemini-3.1-flash-lite-preview"
    mock_load_dotenv.assert_called_once()
    mock_configure.assert_not_called()
    mock_print.assert_called_once_with(
        "WARNING: GEMINI_API_KEY tidak ditemukan di environment!"
    )


def test_config_uses_custom_model_name(monkeypatch):
    mock_load_dotenv = MagicMock()
    mock_configure = MagicMock()
    mock_print = MagicMock()

    monkeypatch.setattr("dotenv.load_dotenv", mock_load_dotenv)
    monkeypatch.setattr("google.generativeai.configure", mock_configure)
    monkeypatch.setattr("builtins.print", mock_print)

    module = _import_fresh_config(
        monkeypatch,
        api_key="dummy-key",
        model_name="gemini-custom-model",
    )

    assert module.GEMINI_API_KEY == "dummy-key"
    assert module.GEMINI_MODEL_NAME == "gemini-custom-model"


def test_config_calls_genai_configure_when_api_key_exists(monkeypatch):
    mock_load_dotenv = MagicMock()
    mock_configure = MagicMock()
    mock_print = MagicMock()

    monkeypatch.setattr("dotenv.load_dotenv", mock_load_dotenv)
    monkeypatch.setattr("google.generativeai.configure", mock_configure)
    monkeypatch.setattr("builtins.print", mock_print)

    _import_fresh_config(monkeypatch, api_key="secret-key", model_name=None)

    mock_load_dotenv.assert_called_once()
    mock_configure.assert_called_once_with(api_key="secret-key")
    mock_print.assert_not_called()
