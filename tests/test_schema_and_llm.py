"""
Tests for Schema definitions and LLM Providers (Mock & Structured).
"""

import pytest
from nexus_agent.core.schema import (
    AgentConfig,
    AgentState,
    AgentStatus,
    Message,
    ToolCall,
    ToolResult,
    TaskStep
)
from nexus_agent.core.llm import DeterministicMockProvider, get_llm_provider


def test_schema_instantiation():
    config = AgentConfig(provider="mock", model="test-model", max_iterations=10)
    assert config.provider == "mock"
    assert config.max_iterations == 10

    state = AgentState(task_id="task_123", goal="Build something awesome")
    assert state.status == AgentStatus.IDLE
    assert len(state.steps) == 0

    tool_call = ToolCall(id="c1", name="write_file", arguments={"path": "a.txt", "content": "hi"})
    assert tool_call.name == "write_file"
    assert tool_call.arguments["path"] == "a.txt"


def test_mock_llm_provider_scripting():
    config = AgentConfig(provider="mock")
    mock_llm = DeterministicMockProvider(config)

    # Script custom turns
    mock_llm.add_scripted_turn(
        thought="First step: Plan",
        tool_call=ToolCall(id="c1", name="read_file", arguments={"path": "sample.py"}),
        content="Reading sample.py"
    )
    mock_llm.add_scripted_turn(
        thought="Second step: Done",
        tool_call=None,
        content="Mission Complete"
    )

    msgs = [Message(role="user", content="Inspect sample.py")]
    
    # Turn 1
    resp1 = mock_llm.generate(msgs)
    assert resp1["thought"] == "First step: Plan"
    assert len(resp1["tool_calls"]) == 1
    assert resp1["tool_calls"][0].name == "read_file"

    # Turn 2
    resp2 = mock_llm.generate(msgs)
    assert resp2["thought"] == "Second step: Done"
    assert len(resp2["tool_calls"]) == 0
    assert resp2["content"] == "Mission Complete"


def test_factory_llm_provider():
    config = AgentConfig(provider="mock")
    provider = get_llm_provider(config)
    assert isinstance(provider, DeterministicMockProvider)

    # Test Gemini Provider factory
    gemini_cfg = AgentConfig(provider="gemini", api_key="dummy-key")
    from nexus_agent.core.llm import GeminiProvider
    g_provider = get_llm_provider(gemini_cfg)
    assert isinstance(g_provider, GeminiProvider)
    assert g_provider.model == "gemini-2.5-flash"


def test_groq_defaults_and_override(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "groq-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    provider = get_llm_provider(AgentConfig(provider="Groq"))
    assert provider.base_url == "https://api.groq.com/openai/v1"
    assert provider.api_key == "groq-test"
    assert provider.model == "llama-3.3-70b-versatile"
    provider.close()
    custom = get_llm_provider(AgentConfig(
        provider="groq", api_key="explicit", base_url="https://example.invalid/v1", model="custom"
    ))
    assert (custom.api_key, custom.model) == ("explicit", "custom")
    custom.close()
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        get_llm_provider(AgentConfig(provider="groq", base_url="https://example.invalid/v1"))


def test_groq_never_uses_openai_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "wrong-provider")
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        get_llm_provider(AgentConfig(provider="groq"))


def test_groq_tool_round_trip(tmp_path, monkeypatch):
    import json
    import httpx
    from nexus_agent.core.agent import NexusAgent

    monkeypatch.chdir(tmp_path)
    (tmp_path / "example.txt").write_text("sample text", encoding="utf-8")
    config = AgentConfig(provider="groq", api_key="test-key", max_iterations=2)
    agent = NexusAgent(config=config)
    requests = []
    calls = [
        {"id": name, "type": "function", "function": {
            "name": "read_file", "arguments": json.dumps({"path": name + ".txt"})
        }}
        for name in ("example", "missing")
    ]

    def respond(request):
        assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "llama-3.3-70b-versatile"
        assert body["tool_choice"] == "auto"
        requests.append(body)
        reply = {"content": None, "tool_calls": calls} if len(requests) == 1 else {"content": "Done"}
        return httpx.Response(200, json={"choices": [{"message": reply}]})

    agent.llm.close()
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        agent.llm.client = client
        assert agent.run("Read two files").final_output == "Done"
    assert len(requests) == 2
    history = requests[1]["messages"]
    assert [m["role"] for m in history] == ["system", "user", "assistant", "tool", "tool"]
    assert history[2]["tool_calls"] == calls
    assert history[3]["tool_call_id"] == "example"
    assert "sample text" in history[3]["content"]
    assert history[4]["tool_call_id"] == "missing"
    assert "FAILURE" in history[4]["content"]


@pytest.mark.parametrize("name, expected", [
    ("ollama", "http://localhost:11434/v1"),
    ("vllm", "http://localhost:8000/v1"),
    ("deepseek", "https://api.deepseek.com"),
    ("openai", "https://api.openai.com/v1"),
])
def test_provider_routing(name, expected, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    provider = get_llm_provider(AgentConfig(provider=name, model="explicit-model"))
    try:
        assert provider.base_url == expected
        assert provider.model == "explicit-model"
        assert provider.api_key == {"openai": "openai-test", "deepseek": "deepseek-test"}.get(name)
    finally:
        provider.close()


def test_unknown_provider_does_not_forward_to_another_service(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    with pytest.raises(ValueError, match="Unknown LLM provider"):
        get_llm_provider(AgentConfig(provider="grqo"))
