import pytest
from pydantic import ValidationError

from vietfin_ai.core.config import Settings


def test_environment_overrides_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("VIETFIN_LOG_LEVEL=WARNING")
    monkeypatch.setenv("VIETFIN_LOG_LEVEL", "DEBUG")
    assert Settings().log_level == "DEBUG"


def test_invalid_level(monkeypatch):
    monkeypatch.setenv("VIETFIN_LOG_LEVEL", "INVALID")
    with pytest.raises(ValidationError):
        Settings()
