import pytest

from image_agent.config import AppConfig


def test_uses_confirmed_local_defaults(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    for key in (
        "IMAGE_AGENT_LEMONADE_URL",
        "IMAGE_AGENT_CONNECT_TIMEOUT",
        "IMAGE_AGENT_READ_TIMEOUT",
    ):
        monkeypatch.delenv(key, raising=False)

    config = AppConfig.from_env()

    assert config.lemonade_base_url == "http://127.0.0.1:13305"
    assert config.interpreter_model == "Qwen2.5-1.5B-Instruct-GGUF-Q6_K"
    assert config.connect_timeout == 5.0
    assert config.read_timeout == 120.0


def test_reads_local_environment_overrides(monkeypatch):
    monkeypatch.setenv("IMAGE_AGENT_LEMONADE_URL", "http://localhost:13305/")
    monkeypatch.setenv("IMAGE_AGENT_CONNECT_TIMEOUT", "2.5")
    monkeypatch.setenv("IMAGE_AGENT_READ_TIMEOUT", "45")

    config = AppConfig.from_env()

    assert config.lemonade_base_url == "http://localhost:13305"
    assert config.connect_timeout == 2.5
    assert config.read_timeout == 45.0


def test_reads_interpreter_model_from_user_configure_file(monkeypatch, tmp_path):
    config_dir = tmp_path / ".config" / "image-agent"
    config_dir.mkdir(parents=True)
    (config_dir / "configure").write_text('[interpreter]\nmodel = "Bonsai"\n', encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))

    config = AppConfig.from_env()

    assert config.interpreter_model == "Bonsai"


def test_cli_interpreter_model_override_has_priority_over_config(monkeypatch, tmp_path):
    config_dir = tmp_path / ".config" / "image-agent"
    config_dir.mkdir(parents=True)
    (config_dir / "configure").write_text('[interpreter]\nmodel = "Bonsai"\n', encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))

    config = AppConfig.from_env(interpreter_model="Qwen3")

    assert config.interpreter_model == "Qwen3"


def test_rejects_invalid_interpreter_config(monkeypatch, tmp_path):
    config_dir = tmp_path / ".config" / "image-agent"
    config_dir.mkdir(parents=True)
    (config_dir / "configure").write_text('[interpreter]\nmodel = 42\n', encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))

    with pytest.raises(ValueError, match="interpreter.model"):
        AppConfig.from_env()


@pytest.mark.parametrize("url", ["", "localhost:13305", "ftp://host/path", "http://"])
def test_rejects_invalid_base_urls(monkeypatch, url):
    monkeypatch.setenv("IMAGE_AGENT_LEMONADE_URL", url)
    with pytest.raises(ValueError):
        AppConfig.from_env()


@pytest.mark.parametrize("value", ["0", "-1", "not-a-number"])
def test_rejects_invalid_timeouts(monkeypatch, value):
    monkeypatch.setenv("IMAGE_AGENT_CONNECT_TIMEOUT", value)
    with pytest.raises(ValueError):
        AppConfig.from_env()


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_rejects_non_finite_timeouts(monkeypatch, value):
    monkeypatch.setenv("IMAGE_AGENT_CONNECT_TIMEOUT", value)
    with pytest.raises(ValueError):
        AppConfig.from_env()


def test_uses_xdg_pictures_directory_as_default_output_directory(monkeypatch, tmp_path):
    config_dir = tmp_path / ".config"
    config_dir.mkdir()
    (config_dir / "user-dirs.dirs").write_text(
        'XDG_PICTURES_DIR="$HOME/Obrazy"\n', encoding="utf-8"
    )
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("IMAGE_AGENT_OUTPUT_DIR", raising=False)

    config = AppConfig.from_env()

    assert config.output_dir == str(tmp_path / "Obrazy" / "lemonade")


def test_falls_back_to_english_pictures_directory_when_xdg_config_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("IMAGE_AGENT_OUTPUT_DIR", raising=False)

    config = AppConfig.from_env()

    assert config.output_dir == str(tmp_path / "Pictures" / "lemonade")


def test_uses_existing_polish_pictures_directory_when_xdg_config_missing(monkeypatch, tmp_path):
    (tmp_path / "Obrazy").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("IMAGE_AGENT_OUTPUT_DIR", raising=False)

    config = AppConfig.from_env()

    assert config.output_dir == str(tmp_path / "Obrazy" / "lemonade")


def test_reads_output_directory_environment_override(monkeypatch, tmp_path):
    monkeypatch.setenv("IMAGE_AGENT_OUTPUT_DIR", str(tmp_path / "custom-output"))

    config = AppConfig.from_env()

    assert config.output_dir == str(tmp_path / "custom-output")


def test_config_rejects_non_table_interpreter_section_with_type_error(tmp_path):
    from image_agent.config import _read_interpreter_model

    config_path = tmp_path / "configure"
    config_path.write_text('interpreter = []\n', encoding="utf-8")

    with pytest.raises(TypeError, match="interpreter.*table"):
        _read_interpreter_model(config_path)
