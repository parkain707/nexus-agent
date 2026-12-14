"""Smoke test the installed package. Run with python -I outside the checkout."""

from pathlib import Path

from fastapi.testclient import TestClient
from uvicorn.protocols.websockets.auto import AutoWebSocketsProtocol

import nexus_agent
from nexus_agent.ui.web.server import app


def main():
    checkout = Path(__file__).resolve().parents[1]
    assert Path(nexus_agent.__file__).resolve().parent != checkout / "nexus_agent"
    assert AutoWebSocketsProtocol is not None, "No WebSocket backend installed"
    with TestClient(app) as client:
        home = client.get("/")
        home.raise_for_status()
        assert 'value="groq"' in home.text
        for asset in ("/static/style.css", "/static/app.js"):
            assert asset in home.text
            response = client.get(asset)
            response.raise_for_status()
            assert response.content
        with client.websocket_connect("/ws/stream") as ws:
            assert ws.receive_json()["type"] == "welcome"
    print("Installed dashboard, assets and WebSocket passed.")


if __name__ == "__main__":
    main()
