"""
Rich Interactive Terminal CLI Interface for Nexus-Agent (Agent 2: Iris).
Features cyberpunk ASCII banners, live spinners, colorful streaming diffs, and interactive prompts.
"""

import sys
import os
import click
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.markdown import Markdown
from rich.table import Table
from rich.syntax import Syntax

from nexus_agent.version import __version__
from nexus_agent.core.schema import AgentConfig, AgentStatus
from nexus_agent.core.agent import NexusAgent
from nexus_agent.core.llm import CHAT_PROVIDERS
from nexus_agent.tools import create_default_registry

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

console = Console(safe_box=True)

BANNER = r"""[bold cyan]
  _   _ _____ _   _ _   _ ____        _     ____ _____ _   _ _____ 
 | \ | | ____| \ | | | | / ___|      / \   / ___| ____| \ | |_   _|
 |  \| |  _| |  \| | | | \___ \     / _ \ | |  _|  _| |  \| | | |  
 | |\  | |___| |\  | |_| |___) |   / ___ \| |_| | |___| |\  | | |  
 |_| \_|_____|_| \_|\___/|____/   /_/   \_\\____|_____|_| \_| |_|  
[/bold cyan][dim white]Autonomous Engineering & Self-Healing ReAct Engine v""" + __version__ + r"""[/dim white]
"""


def display_banner():
    console.print(BANNER)


@click.group()
@click.version_option(version=__version__, prog_name="nexus-agent")
def main():
    """Nexus-Agent: Next-Gen Autonomous AI Engineering Agent."""
    pass


@main.command()
@click.argument("goal", required=True)
@click.option("--provider", type=click.Choice(
    ["mock", "groq", "openai", "anthropic", "claude", "gemini", "google", "ollama", "deepseek", "vllm"],
    case_sensitive=False,
))
@click.option("--model", help="Override the provider's default model.")
@click.option("--max-iters", default=25, type=click.IntRange(1, 100))
@click.option("--api-key", help="Prefer the provider's API key environment variable.")
@click.option("--env-file", type=click.Path(exists=True, dir_okay=False),
              help="Read settings from a trusted file created by nexus-agent config.")
def run(goal, provider, model, max_iters, api_key, env_file):
    """Run a task. Defaults to offline mock unless configured explicitly."""
    from dotenv import dotenv_values
    import httpx

    settings = dotenv_values(env_file, interpolate=False) if env_file else {}
    saved_provider = (settings.get("NEXUS_LLM_PROVIDER") or "mock").lower()
    provider = provider or saved_provider
    if provider == saved_provider:
        model = model or settings.get("NEXUS_MODEL")
    model = model or "mock-model"
    if provider in CHAT_PROVIDERS and model == "mock-model":
        model = CHAT_PROVIDERS[provider][1] or "mock-model"
    key_name = KEY_NAMES.get(provider)
    if key_name:
        api_key = api_key or os.getenv(key_name) or settings.get(key_name)

    display_banner()
    console.print(Panel(f"[bold green]Target Goal:[/bold green] {goal}\n[dim]Provider: {provider} | Model: {model}[/dim]", border_style="cyan"))
    config = AgentConfig(provider=provider, model=model, max_iterations=max_iters, api_key=api_key)
    try:
        agent = NexusAgent(config=config)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    def cli_callback(event_type: str, data: dict):
        if event_type == "thought":
            step = data.get("step", 0)
            thought = data.get("thought", "")
            console.print(f"\n[bold yellow]── Step {step} ── Thinking[/bold yellow]")
            console.print(Panel(thought, border_style="yellow", subtitle="[dim]Chain of Thought[/dim]"))
        elif event_type == "tool_call":
            tool_data = data.get("tool", {})
            name = tool_data.get("name", "tool")
            args = tool_data.get("arguments", {})
            console.print(f"[bold magenta]>> Action:[/bold magenta] Calling [bold cyan]{name}[/bold cyan] with args: [dim]{args}[/dim]")
        elif event_type == "tool_result":
            res = data.get("result", {})
            success = res.get("success", False)
            out = res.get("output", "")
            err = res.get("error", "")
            if success:
                console.print(f"[bold green][OK] Observation:[/bold green]")
                if len(out) > 500:
                    console.print(f"[dim]{out[:500]}... [Truncated][/dim]")
                else:
                    console.print(f"[dim]{out}[/dim]")
            else:
                console.print(f"[bold red][ERROR] Observation (Self-Healing Triggered):[/bold red] {err}")
        elif event_type == "reflection":
            console.print(f"[bold red][!] Reflection Alert:[/bold red] {data.get('warning')}")

    agent.register_callback(cli_callback)

    try:
        with console.status("Running task..."):
            final_state = agent.run(goal)
    except httpx.HTTPStatusError as exc:
        raise click.ClickException(f"{provider} returned HTTP {exc.response.status_code}. Check the model and API key.") from exc
    except httpx.HTTPError as exc:
        raise click.ClickException(f"Could not reach {provider}.") from exc
    except (ValueError, KeyError, IndexError) as exc:
        raise click.ClickException(f"Invalid response from {provider}.") from exc
    finally:
        agent.llm.close()

    console.print("\n" + "=" * 60)
    if final_state.status == AgentStatus.COMPLETED:
        console.print(Panel(
            Markdown(final_state.final_output or "Goal achieved successfully."),
            title="[bold green][MISSION ACCOMPLISHED][/bold green]",
            border_style="green"
        ))
    else:
        console.print(Panel(
            f"[bold red]Execution Failed or Exceeded Limit:[/bold red] {final_state.error}",
            title="[bold red][EXECUTION INCOMPLETE][/bold red]",
            border_style="red"
        ))
        raise click.exceptions.Exit(1)


@main.command()
def tools():
    """List all registered tools available to Nexus-Agent."""
    display_banner()
    registry = create_default_registry()
    table = Table(title="[bold cyan]Nexus-Agent Built-in Tool Arsenal[/bold cyan]", border_style="cyan")
    table.add_column("Tool Name", style="bold green", no_wrap=True)
    table.add_column("Category", style="magenta")
    table.add_column("Description", style="white")

    for tool in registry.list_tools():
        table.add_row(tool.name, tool.category.value, tool.description)

    console.print(table)


@main.command()
@click.option("--host", default="127.0.0.1", help="Web host interface")
@click.option("--port", default=8000, help="Web port")
@click.option("--no-browser", is_flag=True, help="Do not open browser automatically")
def web(host: str, port: int, no_browser: bool):
    """Launch the Cyberpunk Glassmorphism Mission Control Web Dashboard."""
    import socket
    import threading
    import time
    import webbrowser

    display_banner()

    # Check port availability and auto-fallback if busy
    target_port = port
    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, target_port)) != 0:
                # Port is available
                break
            else:
                target_port += 1
                if target_port > port + 10:
                    break

    if target_port != port:
        console.print(f"[bold yellow][!] Notice: Port {port} is occupied. Automatically switching to http://{host}:{target_port}[/bold yellow]")

    target_url = f"http://{host}:{target_port}"
    console.print(f"[bold green][START] Launching Nexus Web Mission Control on {target_url}[/bold green]")
    console.print("[dim]Press Ctrl+C to terminate the web server.[/dim]\n")

    if not no_browser:
        def open_browser():
            time.sleep(1.2)
            try:
                webbrowser.open(target_url)
            except Exception:
                pass
        threading.Thread(target=open_browser, daemon=True).start()

    try:
        import uvicorn
        from nexus_agent.ui.web.server import app
        uvicorn.run(app, host=host, port=target_port, log_level="info")
    except ImportError:
        console.print("[bold red]Error: uvicorn is required to run the web server. Install with `pip install uvicorn fastapi`[/bold red]")


@main.command()
def interactive():
    """Enter interactive REPL conversational mode."""
    display_banner()
    console.print("[bold cyan]Entering Interactive Command Mode. Type 'exit' or 'quit' to end session.[/bold cyan]\n")
    agent = NexusAgent(config=AgentConfig(provider="mock"))

    while True:
        try:
            prompt = console.input("[bold green]nexus-agent>[/bold green] ")
            if prompt.strip().lower() in ["exit", "quit", "q"]:
                console.print("[dim]Exiting Nexus-Agent session. Goodbye![/dim]")
                break
            if not prompt.strip():
                continue
            final_state = agent.run(prompt)
            console.print(f"\n[bold cyan]Result:[/bold cyan] {final_state.final_output}\n")
        except (KeyboardInterrupt, EOFError):
            break


@main.command()
def bench():
    """Measure local AST and SQLite operations and exercise the mock loop."""
    import ast
    import tempfile
    from pathlib import Path
    from time import perf_counter
    from nexus_agent.core.memory import PersistentKnowledgeStore
    from nexus_agent.core.llm import DeterministicMockProvider
    from nexus_agent.core.schema import ToolCall

    start = perf_counter()
    for _ in range(100):
        ast.parse("def double(x): return x * 2")
    click.echo(f"AST Syntax Engine (100 parses) {(perf_counter() - start) * 1000:.2f} ms")
    with tempfile.TemporaryDirectory() as tmp:
        cfg = AgentConfig(memory_db_path=str(Path(tmp) / "bench.db"))
        store = PersistentKnowledgeStore(cfg.memory_db_path)
        start = perf_counter()
        for i in range(50):
            store.record_knowledge(f"key_{i}", f"val_{i}")
        click.echo(f"SQLite (50 writes) {(perf_counter() - start) * 1000:.2f} ms")
        mock = DeterministicMockProvider(cfg)
        mock.add_scripted_turn("Read missing file", ToolCall(
            id="missing", name="read_file", arguments={"path": str(Path(tmp) / "missing.txt")}
        ))
        mock.add_scripted_turn("Finish", content="Done")
        state = NexusAgent(config=cfg, llm_provider=mock).run("Exercise error reporting")
        if state.status != AgentStatus.COMPLETED or not store.recall_reflections("read_file"):
            raise click.ClickException("Mock failure reporting check failed.")
        click.echo("Mock failure reporting passed.")


KEY_NAMES = {
    **{name: key for name, (_, _, key) in CHAT_PROVIDERS.items() if key},
    "gemini": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}


@main.command()
@click.option("--provider", type=click.Choice([*KEY_NAMES, "mock", "ollama"]),
              prompt="Provider", default="openai")
@click.option("--model", help="Model name")
@click.option("--api-key", prompt="API key (blank keeps existing value)", default="", hide_input=True)
def config(provider, model, api_key):
    """Update provider settings in .env while preserving unrelated entries."""
    from dotenv import set_key

    defaults = {name: model for name, (_, model, _) in CHAT_PROVIDERS.items()}
    model = model or click.prompt("Model", default=defaults.get(provider, "mock-model"))
    set_key(".env", "NEXUS_LLM_PROVIDER", provider)
    set_key(".env", "NEXUS_MODEL", model)
    if api_key.strip() and provider in KEY_NAMES:
        set_key(".env", KEY_NAMES[provider], api_key.strip())
    click.echo("Saved .env. Run with nexus-agent run --env-file .env GOAL")


@main.command()
@click.argument("template", type=click.Choice(["fastapi", "cli", "custom-tool"], case_sensitive=False))
@click.option("--name", default=None, help="Target file or project name")
def scaffold(template: str, name: str):
    """Instantly scaffold production-grade boilerplate modules."""
    display_banner()
    template = template.lower()
    console.print(f"[bold cyan][SCAFFOLD] Generating '{template}' architecture template...[/bold cyan]\n")

    if template == "fastapi":
        target = name or "api_service.py"
        code = '''from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional

app = FastAPI(title="Nexus Microservice API", version="1.0.0")

class Item(BaseModel):
    id: int
    name: str = Field(..., description="Item title")
    description: Optional[str] = None

db: List[Item] = []

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "online"}

@app.get("/items", response_model=List[Item])
def list_items():
    return db

@app.post("/items", response_model=Item)
def create_item(item: Item):
    db.append(item)
    return item
'''
    elif template == "cli":
        target = name or "cli_tool.py"
        code = '''import click
from rich.console import Console
from rich.panel import Panel

console = Console()

@click.group()
def cli():
    """Nexus CLI Developer Utility."""
    pass

@cli.command()
@click.argument("query")
def run(query: str):
    """Process developer query."""
    console.print(Panel(f"[bold green]Running Query:[/bold green] {query}", border_style="cyan"))

if __name__ == "__main__":
    cli()
'''
    else:  # custom-tool
        target = name or "custom_plugin_tool.py"
        code = '''from pydantic import BaseModel, Field
from nexus_agent.core.schema import ToolCategory
from nexus_agent.tools.base import BaseTool

class PluginInput(BaseModel):
    parameter: str = Field(..., description="Action argument")

class CustomPluginTool(BaseTool):
    name = "custom_action"
    description = "Executes an advanced domain-specific automated action."
    category = ToolCategory.CUSTOM
    args_schema = PluginInput

    def run(self, parameter: str) -> str:
        # Business logic goes here
        return f"Custom action executed successfully with: {parameter}"
'''

    with open(target, "w", encoding="utf-8") as f:
        f.write(code)

    console.print(Panel(
        f"[bold green]✔ Successfully generated '[bold white]{target}[/bold white]'![/bold green]\n"
        f"[dim]Template: {template} | Status: Ready to execute[/dim]",
        title="[bold green]SCAFFOLD COMPLETE[/bold green]",
        border_style="green"
    ))


@main.command()
def radar():
    """Read the current repository metrics from GitHub CLI."""
    import subprocess
    import json

    try:
        proc = subprocess.run(
            ["gh", "api", "repos/parkain707/nexus-agent"],
            capture_output=True, text=True, check=True, timeout=10, encoding="utf-8",
        )
        data = json.loads(proc.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise click.ClickException("GitHub metrics unavailable. Check gh auth status and connectivity.") from exc

    for label, key in [("GitHub Stars", "stargazers_count"), ("Forks", "forks_count"),
                       ("Subscribers", "subscribers_count"), ("Open issues and PRs", "open_issues_count")]:
        click.echo(f"{label}  {data.get(key, 'unavailable')}")


if __name__ == "__main__":
    main()
