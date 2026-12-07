"""E2E testy subprocess/entrypoint dla publicznego CLI image-agent (PL/EN).

Uruchamiają prawdziwy proces `python3 -m image_agent` z PYTHONPATH=src,
nie wywołują main() bezpośrednio, nie dotykają Lemonade ani modeli.
"""

from __future__ import annotations

import os
import subprocess
import sys

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def _run_cli(
    *args: str, env_extra: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(PROJECT_ROOT, "src")
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "image_agent", *args],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


class TestHelpDefaultPolish:
    def test_default_help_is_polish(self):
        result = _run_cli("--help")
        assert result.returncode == 0
        assert "Szerokość generowania" in result.stdout
        assert "Generation width" not in result.stdout

    def test_short_h_alias(self):
        result = _run_cli("-h")
        assert result.returncode == 0
        assert "--help" in result.stdout


class TestHelpEnglish:
    def test_help_lang_en(self):
        result = _run_cli("--help", "--lang", "EN")
        assert result.returncode == 0
        assert "Generation width in pixels" in result.stdout
        assert "Generation height in pixels" in result.stdout
        assert "Interface language: PL or EN" in result.stdout
        assert "Szerokość" not in result.stdout

    def test_short_h_lang_en(self):
        result = _run_cli("-h", "--lang", "EN")
        assert result.returncode == 0
        assert "--help" in result.stdout
        assert "Generation width in pixels" in result.stdout

    def test_short_l_lang_en_help(self):
        result = _run_cli("-l", "EN", "--help")
        assert result.returncode == 0
        assert "Generation width in pixels" in result.stdout

    def test_lang_eq_en_help(self):
        result = _run_cli("--lang=EN", "--help")
        assert result.returncode == 0
        assert "Generation width in pixels" in result.stdout


class TestInvalidLang:
    def test_unsupported_lang_fails(self):
        result = _run_cli("--lang", "FR")
        assert result.returncode == 2


class TestWidthWithoutHeight:
    def test_width_without_height_polish(self):
        result = _run_cli("Wygeneruj obraz", "--width", "512")
        assert result.returncode == 2
        assert "muszą być podane razem" in result.stderr

    def test_width_without_height_english(self):
        result = _run_cli("Wygeneruj obraz", "--width", "512", "--lang", "EN")
        assert result.returncode == 2
        assert "must be provided together" in result.stderr


class TestJsonWithoutRequest:
    def test_json_without_request_on_tty_fails(self):
        result = _run_cli("--json")
        assert result.returncode == 2


class TestShortFlagsInHelp:
    def test_short_flags_visible_in_help_pl(self):
        result = _run_cli("--help")
        assert result.returncode == 0
        for flag in ("-m", "-w", "-H", "-n", "-c", "-s", "-o", "-j", "-d", "-l"):
            assert flag in result.stdout

    def test_short_flags_visible_in_help_en(self):
        result = _run_cli("--help", "--lang", "EN")
        assert result.returncode == 0
        for flag in ("-m", "-w", "-H", "-n", "-c", "-s", "-o", "-j", "-d", "-l"):
            assert flag in result.stdout
