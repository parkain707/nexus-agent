# Nexus-Agent

[English](README.md) · [한국어](README_KO.md) · [日本語](README_JA.md)

[![CI](https://github.com/parkain707/nexus-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/parkain707/nexus-agent/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Nexus-Agent is a Python coding agent with a terminal interface and a local web dashboard. A model can request tools, inspect their output and try another step. The offline provider lets you test the same loop with scripted responses.

## Try it without an API key

Use Python 3.10–3.12 in a fresh virtual environment. From a terminal, run

```sh
git clone https://github.com/parkain707/nexus-agent.git
cd nexus-agent
python -m pip install .
python examples/quickstart.py
```

The example writes and reads a Python file in a temporary folder. Look for `1 | print('Hello from Nexus-Agent!')`. Both tool calls run locally. The mock supplies the plan, so this example measures tool execution only.

```sh
nexus-agent tools
nexus-agent run --provider mock "hello"
nexus-agent web --no-browser
```

Open the local address printed by the last command, usually `http://127.0.0.1:8000`. Choose **Mock**, type `hello` and launch a run to see the status change to **COMPLETED**. Stop the server with Ctrl+C.

> **Run in an isolated workspace.** Tools can write files, invoke Git and run shell commands with your permissions. This includes mock tasks. The command filter provides no process isolation. Keep the dashboard on loopback. It has no login and streams events to connected clients. Only use hosted providers with data you can share, including tool output.

## Use a model

Set the relevant environment variable before launching the CLI or dashboard. Hosted requests may incur charges. Start with a small iteration limit in a disposable workspace.

| Provider | Default model | Configuration |
| --- | --- | --- |
| `mock` | Scripted responses | No key |
| [`groq`](https://console.groq.com/docs/openai) | `llama-3.3-70b-versatile` | `GROQ_API_KEY` |
| `openai` | `gpt-4o` | `OPENAI_API_KEY` |
| [`deepseek`](https://api-docs.deepseek.com/) | `deepseek-flash` | `DEEPSEEK_API_KEY` |
| [`ollama`](https://docs.ollama.com/api/openai-compatibility) | `llama3.2` | Local service on port 11434 |
| `vllm` | Pass `--model` | Local service on port 8000 |

```sh
nexus-agent run --provider groq --max-iters 3 "Read README.md and summarize the installation steps"
```

Use `--model` to override the default. To save CLI settings, run `nexus-agent config --provider groq` and follow the prompts. This writes a plaintext `.env`. Keep it private and outside the agent workspace when possible. Load only a trusted file with `nexus-agent run --env-file .env "hello"`. An explicit provider flag overrides the saved selection. The process environment takes precedence over saved keys. The dashboard uses the server environment.

The Gemini and Anthropic adapters currently return text only. The Anthropic adapter can fall back to Gemini if a Gemini key is present. For tool use, choose a model that supports [function calling](https://console.groq.com/docs/tool-use/local-tool-calling).

## What happens during a run

1. The agent sends the goal and registered tool schemas to the provider.
2. Each requested tool gets a matching result. A missing file, invalid Python syntax during a validated write, or a nonzero command exit is reported to the model. The next step depends on its reply.
3. The agent blocks the third identical call and reports the skipped call. It stops on a final response or the iteration limit.

The local SQLite file `nexus_memory.db` may contain error text and file snapshots. Keep it private. Inspect changes with `git diff` and run your project tests before accepting them.

## Develop and verify

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
nexus-agent bench
```

[The end-to-end test](tests/e2e/test_autonomous_coding.py) checks a failing command, the recorded error, a scripted edit and a successful rerun. [Provider tests](tests/test_schema_and_llm.py) use simulated HTTP responses without real keys. CI also installs the wheel and checks the dashboard outside the checkout.

See [contributing](CONTRIBUTING.md), [changes](CHANGELOG.md), [custom tools](examples/custom_tool.py) and [open issues](https://github.com/parkain707/nexus-agent/issues). Distributed under the [MIT license](LICENSE).
