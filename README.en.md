# KIsiert AgentBridge

[Deutsch](README.md) | English · [Product page](https://okhlioub-web.github.io/kisiert-agentbridge/en.html)

**Local AI. More reliable tool calls.**

AgentBridge is an experimental, local OpenAI-compatible validation proxy for agents and model servers. It checks generated function calls against the tools and JSON schemas provided by the client. Invalid responses trigger a bounded retry; the bridge does not silently change arguments or execute tools.

**Status: 0.1.0 alpha.** Not production-ready. Backend integrations described below are targets, not verified compatibility claims.

## Quick start

Requires Python 3.10+ and a separately running local OpenAI-compatible server.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
kisiert-agentbridge --backend http://127.0.0.1:8000/v1 --port 8010
curl http://127.0.0.1:8010/health
curl http://127.0.0.1:8010/v1/models
```

Configure your agent's OpenAI-compatible base URL as `http://127.0.0.1:8010/v1`, select the exact model ID returned by `/v1/models`. For a backend that requires a key, set `KISIERT_BACKEND_API_KEY` locally; do not commit credentials. The bridge does not forward the client key.

Hermes, oMLX, Ollama, LM Studio and llama.cpp are integration targets. Their behavior has not yet been verified with real models. `/health` checks the bridge, not backend availability. See the [German README](README.md) for a complete example request.

## Safety and limitations

The server binds to IPv4 loopback; the configured backend must use an explicit loopback address. Browser Origin requests are rejected. There is no telemetry or content logging. Other local processes can access the bridge: it is neither an authorization layer nor a sandbox. Valid tool calls can still be dangerous or incorrect; the agent remains responsible for authorization and execution. Retries can change model intent.

Chat completions support one choice. With `stream: true`, the bridge emits SSE after validating the complete upstream response. The first event arrives after generation completes. Vision pass-through and real model behavior have not been verified. JSON Schema support restricts external references and schema identifiers. Untrusted requests or schemas are outside this alpha's intended use.

## Contributing

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

Tests use mocked responses and a local test server. See the [integration and benchmark guide](docs/integrations.md) for running a real model comparison. Contributions and reproducible reports are welcome. Never include credentials, private prompts or customer data. See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [ROADMAP.md](ROADMAP.md).

Apache-2.0. An independent project associated with [KIsiert](https://kisiert.de), not an official product of the named providers.
