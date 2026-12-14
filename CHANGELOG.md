# Changelog

All notable changes to Nexus-Agent will be documented in this file.

## Unreleased

- Include the UTC offset in task and message timestamps.
- Add Groq to the CLI, Python provider factory and local dashboard (#2).
- Keep tool requests paired with results, including failed and skipped calls.
- Mark nonzero shell exits as tool failures. Direct calls to ExecuteCommandTool.run now raise RuntimeError on failure.
- Ship the dashboard assets and WebSocket dependency in the wheel. Check the installed application in CI.
- Use separate provider credentials, reject unknown providers and load CLI settings only with --env-file.
- Report measured benchmark results and unavailable GitHub metrics without placeholder scores.
- Add a Japanese guide (#3), refresh the English and Korean instructions and include a scripted offline example.

## [1.0.0] - 2026-09-12

### Initial Release
- **Core ReAct Engine**: Dynamic goal decomposition, self-healing reflection loop, and loop detection.
- **AST-Aware File Operations**: Pre-validation of Python syntax before writing or modifying files.
- **Sandboxed Shell**: Security blacklist pattern matcher and execution timeout safeguards.
- **Hierarchical Memory**: Working context sliding buffer and SQLite persistent reflection journal.
- **Dual Interface UX**:
  - Rich TUI terminal with cyberpunk banners, spinners, and live diff viewers.
  - Cyberpunk Glassmorphism Web Mission Control dashboard with real-time WebSocket telemetry.
- **Multi-Provider LLM Abstraction**: Supports OpenAI, Anthropic, Gemini, Ollama, DeepSeek, and offline Deterministic Mock.
- **Comprehensive Quality Assurance**: 15 unit, integration, and E2E self-healing test cases with 100% pass rate.
- **Deployment & Packaging**: Dockerfile, docker-compose.yml, GitHub Actions CI workflow, and bilingual (English & Korean) documentation.
