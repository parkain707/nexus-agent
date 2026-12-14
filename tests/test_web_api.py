"""
Tests for FastAPI Web Mission Control server and endpoints.
"""

from fastapi.testclient import TestClient
from nexus_agent.ui.web.server import app

client = TestClient(app)


def test_web_status_endpoint():
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "version" in data


def test_web_tools_endpoint():
    response = client.get("/api/tools")
    assert response.status_code == 200
    tools = response.json()
    assert isinstance(tools, list)
    assert len(tools) >= 5
    tool_names = [t["name"] for t in tools]
    assert "read_file" in tool_names
    assert "write_file" in tool_names
    assert "execute_command" in tool_names


def test_web_run_endpoint(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    payload = {
        "goal": "Write a hello world script",
        "provider": "mock",
        "max_iterations": 3
    }
    response = client.post("/api/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "started"


def test_web_chat_endpoint():
    payload = {
        "message": "안녕하세요",
        "session_id": "test_chat_session",
        "provider": "mock"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "Nexus-Agent" in data["reply"]


def test_groq_missing_key_after_switch(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 200
    for path, field in [("/api/chat", "message"), ("/api/run", "goal")]:
        response = client.post(path, json={field: "hello", "provider": "groq"})
        assert response.status_code == 400
        assert "GROQ_API_KEY" in response.json()["detail"]


def test_stream_can_serialize_task_state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with TestClient(app) as test_client, test_client.websocket_connect("/ws/stream") as ws:
        assert ws.receive_json()["type"] == "welcome"
        assert test_client.post("/api/run", json={"goal": "hello"}).status_code == 200
        first = ws.receive_json()
        assert first["type"] == "state_update"
        assert first["data"]["created_at"].endswith(("Z", "+00:00"))
        assert test_client.get("/api/status").json()["latest_state"]["status"] == "completed"
