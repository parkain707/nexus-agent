"""Run a scripted task in an empty directory without any network calls."""

from pathlib import Path
from tempfile import TemporaryDirectory

from nexus_agent import NexusAgent
from nexus_agent.core.llm import DeterministicMockProvider
from nexus_agent.core.schema import AgentConfig, AgentStatus, ToolCall


def main():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        target = root / "greet.py"
        config = AgentConfig(memory_db_path=str(root / "memory.db"))
        mock = DeterministicMockProvider(config)
        mock.add_scripted_turn("Write a greeting", ToolCall(
            id="write", name="write_file",
            arguments={"path": str(target), "content": "print('Hello from Nexus-Agent!')\n"},
        ))
        mock.add_scripted_turn("Read it back", ToolCall(
            id="read", name="read_file", arguments={"path": str(target)},
        ))
        mock.add_scripted_turn("Done", content="Checked greet.py")
        agent = NexusAgent(config=config, llm_provider=mock)
        state = agent.run("Write and read a Python greeting")
        assert state.status == AgentStatus.COMPLETED
        assert "Hello from Nexus-Agent!" in state.steps[1].observation
        print(state.steps[1].observation.strip())


if __name__ == "__main__":
    main()
