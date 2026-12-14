"""
FastAPI Server for Nexus-Agent Web Mission Control.
Provides RESTful APIs and WebSocket live event streaming for the Glassmorphism Dashboard.
"""

import asyncio
import json
from pathlib import Path
from typing import Dict, List, Optional
from fastapi.encoders import jsonable_encoder
from fastapi import HTTPException, FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, PlainTextResponse
from pydantic import BaseModel

from nexus_agent.version import __version__
from nexus_agent.core.schema import AgentConfig, AgentStatus
from nexus_agent.core.agent import NexusAgent
from nexus_agent.core.llm import CHAT_PROVIDERS
from nexus_agent.tools import create_default_registry

app = FastAPI(title="Nexus-Agent Mission Control", version=__version__)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Active WebSocket connections
active_connections: List[WebSocket] = []
latest_agent_state: Dict = {}


class RunRequest(BaseModel):
    goal: str
    provider: str = "mock"
    model: str = "mock-model"
    max_iterations: int = 25
    api_key: Optional[str] = None


async def broadcast_event(event_type: str, data: dict):
    message = json.dumps({"type": event_type, "data": jsonable_encoder(data)})
    disconnected = []
    for connection in active_connections:
        try:
            await connection.send_text(message)
        except Exception:
            disconnected.append(connection)
    for d in disconnected:
        if d in active_connections:
            active_connections.remove(d)


@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
async def serve_index():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return "<h1>Nexus-Agent Mission Control</h1><p>Static index.html not yet initialized.</p>"


@app.get("/robots.txt", response_class=PlainTextResponse)
async def robots():
    return "User-agent: *\nDisallow: /\n"


@app.get("/api/status")
async def get_status():
    return {
        "status": "online",
        "version": __version__,
        "active_clients": len(active_connections),
        "latest_state": latest_agent_state
    }


@app.get("/api/tools")
async def get_tools():
    registry = create_default_registry()
    return [
        {
            "name": t.name,
            "category": t.category.value,
            "description": t.description
        }
        for t in registry.list_tools()
    ]


@app.get("/api/snapshots")
async def get_snapshots():
    from nexus_agent.core.memory import PersistentKnowledgeStore
    store = PersistentKnowledgeStore()
    return store.list_snapshots(limit=10)


class RollbackRequest(BaseModel):
    snapshot_id: int


@app.post("/api/rollback")
async def rollback_endpoint(req: RollbackRequest):
    from nexus_agent.core.memory import PersistentKnowledgeStore
    store = PersistentKnowledgeStore()
    try:
        result = store.rollback_snapshot(req.snapshot_id)
        await broadcast_event("time_travel_rollback", result)
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


def build_agent(req, max_iterations: int) -> NexusAgent:
    try:
        return NexusAgent(config=AgentConfig(
            provider=req.provider,
            model=req.model,
            max_iterations=max_iterations,
            api_key=req.api_key,
        ))
    except ValueError as exc:
        for _, _, key in CHAT_PROVIDERS.values():
            if key and key in str(exc):
                raise HTTPException(400, f"Set {key} on the server before using this provider.") from exc
        raise HTTPException(400, "Invalid provider settings.") from exc


def run_agent_task(agent: NexusAgent, goal: str, loop: asyncio.AbstractEventLoop):
    def event_callback(event_type: str, data: dict):
        asyncio.run_coroutine_threadsafe(broadcast_event(event_type, data), loop)

    agent.register_callback(event_callback)
    global latest_agent_state
    try:
        state = agent.run(goal)
        latest_agent_state = state.model_dump(mode="json")
    except Exception:
        latest_agent_state = {"status": "failed", "error": "Task failed. Check provider settings and connectivity."}
        event_callback("task_failed", latest_agent_state)
    finally:
        agent.llm.close()
    asyncio.run_coroutine_threadsafe(
        broadcast_event("run_finished", latest_agent_state), loop
    )


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    provider: str = "mock"
    model: str = "mock-model"
    api_key: Optional[str] = None


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    # Each run clears working memory. Keep credentials and callbacks request-local too.
    session_id = req.session_id or "default"
    agent = build_agent(req, 10)
    loop = asyncio.get_event_loop()

    def chat_event_callback(event_type: str, data: dict):
        asyncio.run_coroutine_threadsafe(broadcast_event(event_type, data), loop)

    agent.register_callback(chat_event_callback)

    # Broadcast user message
    await broadcast_event("chat_message", {
        "sender": "user",
        "message": req.message,
        "session_id": session_id
    })

    # Run agent step
    try:
        state = await asyncio.to_thread(agent.run, req.message)
    except Exception as exc:
        raise HTTPException(502, "Task failed. Check provider settings and connectivity.") from exc
    finally:
        agent.llm.close()
    if state.status == AgentStatus.FAILED:
        raise HTTPException(422, state.error)
    reply = state.final_output

    # Broadcast agent reply
    await broadcast_event("chat_message", {
        "sender": "agent",
        "message": reply,
        "session_id": session_id
    })

    return {
        "status": "success",
        "session_id": session_id,
        "reply": reply
    }


@app.post("/api/run")
async def start_run(req: RunRequest, background_tasks: BackgroundTasks):
    loop = asyncio.get_event_loop()
    agent = build_agent(req, req.max_iterations)
    background_tasks.add_task(run_agent_task, agent, req.goal, loop)
    return {"status": "started", "goal": req.goal}


@app.websocket("/ws/stream")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    try:
        # Send initial status
        await websocket.send_text(json.dumps({
            "type": "welcome",
            "data": {
                "message": "Connected to Nexus-Agent Real-Time Stream",
                "version": __version__
            }
        }))
        while True:
            # Keep-alive ping/pong
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in active_connections:
            active_connections.remove(websocket)
