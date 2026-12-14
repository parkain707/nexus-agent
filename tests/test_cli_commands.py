"""
Tests for CLI commands: tools, bench, and version.
"""

from click.testing import CliRunner
from nexus_agent.ui.cli import main


def test_cli_version():
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert "1.0.0" in result.output


def test_cli_tools():
    runner = CliRunner()
    result = runner.invoke(main, ["tools"])
    assert result.exit_code == 0
    assert "read_file" in result.output
    assert "write_file" in result.output


def test_cli_bench():
    runner = CliRunner()
    result = runner.invoke(main, ["bench"])
    assert result.exit_code == 0
    assert "Mock failure reporting passed" in result.output
    assert "AST Syntax Engine" in result.output


def test_cli_radar(monkeypatch):
    import subprocess
    from types import SimpleNamespace

    result = SimpleNamespace(stdout='{"stargazers_count": 7, "subscribers_count": 3}')
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: result)
    response = CliRunner().invoke(main, ["radar"])
    assert response.exit_code == 0
    assert "GitHub Stars  7" in response.output
    assert "Subscribers  3" in response.output


def test_cli_radar_offline(monkeypatch):
    import subprocess

    def offline(*args, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "run", offline)
    response = CliRunner().invoke(main, ["radar"])
    assert response.exit_code == 1
    assert "metrics unavailable" in response.output


def test_cli_missing_groq_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-secret")
    result = CliRunner().invoke(main, ["run", "--provider", "groq", "hello"])
    assert result.exit_code == 1
    assert "GROQ_API_KEY" in result.output
    assert "unrelated-secret" not in result.output


def test_saved_groq_config(tmp_path, monkeypatch):
    import httpx
    import json

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    settings = tmp_path / ".env"
    settings.write_text("KEEP=yes\n", encoding="utf-8")
    runner = CliRunner()
    saved = runner.invoke(main, ["config", "--provider", "groq"], input="test-secret\n\n")
    assert saved.exit_code == 0, saved.output
    assert "KEEP=yes" in settings.read_text(encoding="utf-8")
    assert "test-secret" not in saved.output
    requests = []

    def respond(self, request, **kwargs):
        requests.append(request)
        return httpx.Response(200, request=request, json={"choices": [{"message": {"content": "OK"}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    result = runner.invoke(main, ["run", "--env-file", ".env", "hello"])
    assert result.exit_code == 0, result.output
    assert len(requests) == 1
    assert requests[0].headers["Authorization"] == "Bearer test-secret"
    assert json.loads(requests[0].content)["model"] == "llama-3.3-70b-versatile"
    assert "test-secret" not in result.output
