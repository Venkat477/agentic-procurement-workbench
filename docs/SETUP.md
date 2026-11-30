# Setup and configuration

See [README](../README.md) for scope and [Security](../SECURITY.md) before supplying data. These instructions target a local source checkout on macOS/Linux. Windows commands and production deployment are not validated.

## Prerequisites

- Python 3.11 or newer; the current local verification uses Python 3.13.
- Network access to install dependencies. Interactive workflows also need a reachable compatible model provider and credentials.
- Node 22+ for DOM checks; Node 24 is the configured CI version. The served UI itself has no npm dependency.
- `make` for convenience targets, or run the underlying commands below.

## Install and run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
make run
```

Equivalent server command:

```sh
PYTHONPATH=src .venv/bin/python -m procurement_poc.webapp --host 127.0.0.1 --port 8000 --checkpoint .data/checkpoints.sqlite3
```

Open `http://127.0.0.1:8000`. Keep the server bound to loopback: authentication, authorization and a hardened web server are not implemented. A generic non-editable wheel is not the supported deployment artifact; the local tools locate `data/` and `web/` in the source tree.

In **Settings → OpenAI API key**, enter and save your key. Then use **Workflow model configuration → Save and test** to verify the selected provider/model and endpoint. Saving a key confirms local persistence, not provider connectivity. Model configuration is stored in SQLite; environment variables initialize defaults only when there is no saved record. Changing `LLM_MODEL` later does not overwrite saved settings. Runs pin model settings when they start; they resolve credentials on each call, including after resume.

OpenAI credential precedence is **saved Settings key → server environment → `.env`**. The fallback variable is `OPENAI_API_KEY` unless the workflow model specifies a custom credential-variable name. A saved OpenAI key takes precedence over that custom variable too; other providers cannot use the saved OpenAI key. Default OpenAI web search uses the same saved key; an explicit `PROCUREMENT_WEB_SEARCH_KEY_ENV` override uses its own credential.

The password field is write-only and clears after submission. Leaving it blank preserves the existing key. **Remove saved key** restores environment/`.env` fallback. With no OpenAI key, new OpenAI requests fail before planning with **“OpenAI configuration is required”**, a Settings action and the original draft retained. Configure the key, return to Chat and submit again. No request is automatically retried or approved.

Credential values fall back to `.env` in the server's working directory. Supported syntax is literal single-line `KEY=value`, optional `export`, quoted values and comments; no shell execution or variable expansion occurs. Key saves and `.env` credential changes apply to subsequent calls without restarting. Other settings in `.env.example` (model defaults, search provider, Hub token, limits) are not automatically loaded: export them before starting the server, and restart after changing the launch environment. Do not enter credentials in chat, provider options, an endpoint URL or source files.

Keys saved through Settings are shared by this local app and stored unencrypted with owner-only `0600` permissions in a separate file beside the checkpoint database. They are excluded from workflow state, traces, Git and source export. This is a local PoC credential store, not a multi-user secret vault.

## Tavily web research

This project's Tavily adapter requires an API key. Obtain one from the [Tavily dashboard](https://app.tavily.com/) and export it in the terminal that starts the server:

```sh
export TAVILY_API_KEY="your-tavily-key"
export PROCUREMENT_WEB_SEARCH_PROVIDER="tavily"
make run
```

If the app is already running, stop it and restart from that configured terminal. Alternatively, put `TAVILY_API_KEY` in `.env`; with the default `auto` provider, subsequent search calls select Tavily without restarting. Then open **Settings → Web research → Refresh research status**. The UI shows the active provider and credential source, plus setup steps. Tavily has no key-entry control; the new password control is for OpenAI only. Refreshing status does not test the external search service. **Save and test** belongs to the workflow model only. Setting the model's credential-variable field to `TAVILY_API_KEY` does not configure search and would give the workflow model the wrong credential.

The `auto` search provider selects Tavily when its key is present, otherwise OpenAI. The sample laptop corpus does not need public web research; packaging and clinical research examples require a configured search provider. The workflow model still needs its own configuration for all examples.

## Planned decision-provider configuration — immediate P0

TypeSafe / Jev or OpenAI Decisions integration is the next planned workstream for faster decision/classification tasks. **There is currently no decision-provider selector, adapter or setup step to enable it.** The workflow-model setting alone does not activate a Decisions API. Future configuration will distinguish workflow, search and decision providers, include a capability/connection test and per-task enablement, and preserve fallback to the current path. OpenAI should use the existing credential resolver; TypeSafe must use a separately configured key. Exact settings and supported versions will be documented when implemented. See [Decision Models Plan](DECISION_MODELS_PLAN.md).

## Configuration reference

| Setting | Default / behavior |
|---|---|
| `LLM_PROVIDER` | `openai`; initializes workflow model settings |
| `LLM_MODEL` | `OPENAI_MODEL` fallback, then `gpt-4.1-mini` |
| `OPENAI_MODEL` | Legacy default-model alias when `LLM_MODEL` is unset |
| `LLM_BASE_URL` | Empty; optional model-provider endpoint override |
| `LLM_API_KEY_ENV` | Provider's declared credential variable name; stores the name, not its value |
| `OPENAI_API_KEY` | Environment/`.env` fallback for the default workflow model and default public search; saved OpenAI key takes precedence |
| `PROCUREMENT_WEB_SEARCH_PROVIDER` | `auto`: Tavily when `TAVILY_API_KEY` is present, otherwise OpenAI; also accepts `tavily` or `openai` |
| `TAVILY_API_KEY` | Tavily search credential |
| `PROCUREMENT_WEB_SEARCH_MODEL` | `gpt-4.1-mini` for OpenAI search |
| `PROCUREMENT_WEB_SEARCH_KEY_ENV` | `OPENAI_API_KEY`; alternate environment variable for OpenAI search |
| `AGENT_HUB_URL` | Empty selects the local catalog; otherwise remote discovery/invocation transport |
| `AGENT_HUB_TOKEN` | Optional bearer credential for the configured remote Hub |
| `AGENT_HUB_ALLOWED_AGENT_IDS` / `AGENT_HUB_ALLOWED_TOOL_IDS` | Comma-separated workspace allowlists; empty means the catalog's permitted set |
| `PROCUREMENT_ALLOWED_AGENT_IDS` / `PROCUREMENT_ALLOWED_TOOL_IDS` | Legacy aliases when the corresponding `AGENT_HUB_*` variable is unset |
| `WORKFLOW_MAX_STEPS` | `32`; plan-size bound |
| `WORKFLOW_MAX_CONCURRENCY` | `20`; bounded ready-task concurrency |
| `WORKFLOW_MAX_FANOUT` | `100`; maximum input expansion per fan-out |
| `WORKFLOW_REPLAN_CHECKPOINT_EVERY` | `8`; buyer continue/stop checkpoint after this many replans, not a monetary budget |
| `WORKFLOW_POLICY_VERSION` / `WORKFLOW_TOOL_POLICY_VERSION` | Policy labels pinned in the run manifest; legacy `PROCUREMENT_*` aliases remain supported |
| `PROCUREMENT_QUOTE_DB` | Repository `.data/normalized_vendor_quotes.sqlite3`; override for isolated test/demo storage |
| `LANGGRAPH_STRICT_MSGPACK` | Initialized to `true` unless already set; do not disable merely to accept untrusted checkpoint objects |

The model UI exposes additional provider integrations through LangChain. Only `langchain-openai` is installed by default. Other providers need their matching package and provider-specific configuration, and some require additional authentication or endpoints. A visible provider name and a configured credential do **not** establish structured-output compatibility. No complete multi-provider acceptance matrix exists.

OpenAI web search calls the public Responses endpoint separately from the workflow model. A custom `LLM_BASE_URL` does not redirect research. A local workflow model does not make public research offline. Provider calls can incur usage charges; estimates require manually supplied rates and available usage metadata. There is no enforced spend cap.

## Storage and state

| Location | Contents |
|---|---|
| `.data/checkpoints.sqlite3` | LangGraph state, run manifest, model configuration, agent profile edits |
| `.data/checkpoints.traces.sqlite3` | Conversation/run indexes, events, prompts/responses, usage and saved workflow results |
| `.data/checkpoints.credentials.json` | Explicitly saved OpenAI key; unencrypted, owner-only permissions, excluded from Git/export |
| `.data/normalized_vendor_quotes.sqlite3` | Extracted sample-quote records and evidence |
| Browser local storage | Current conversation/UI selection; not an authenticated user identity |

`--checkpoint` changes the workflow database; the trace database and credential file derive their names from that path. It does **not** redirect the quote database; set `PROCUREMENT_QUOTE_DB` separately. SQLite may create `-wal`/`-shm` files. All such files stay out of Git/export. Stop the server before copying a full state backup; copying a live database file alone is not a verified backup procedure. No automatic retention, encryption, archival or history-deletion UI is provided.

After renaming or copying a checkout, recreate `.venv` and install again: virtual environments can contain absolute paths. The Python import remains `procurement_poc`; existing source imports and CLI commands are retained. Structural refactors preserve the public class exports and catalog contracts; arbitrary old pickled Python objects or OS-crash recovery are not promised.

## Verification

```sh
make build-web
make check
npm install --ignore-scripts --no-audit --no-fund
make test-ui
```

The required deterministic command is:

```sh
PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

The DOM harness uses Happy DOM 20.9.0. You may instead set `HAPPY_DOM_PATH` to an existing package directory. `PROCUREMENT_REPLAY_TRACE` enables an additional read-only replay of a **sanitized** exported trace; raw trace exports may contain sensitive data. Dependencies are not fully transitively locked. CI runs need network access for installation but no model API secrets.

## CLI and API

```sh
PYTHONPATH=src .venv/bin/python -m procurement_poc "Source 500 developer laptops" --context-file context.json
```

The optional context file must contain a JSON object. The CLI starts a run and prints its current result; it is not a full interactive approval client. Use the browser to review/resume gates. Starting a new request is not equivalent to resuming an existing run.

The local JSON/SSE API is documented in [Architecture](ARCHITECTURE.md). It is an unauthenticated demonstration interface, not a public service contract.

## Troubleshooting

| Symptom | Check / action |
|---|---|
| Cannot import a model integration | Install the package for the selected provider; check the environment used by the running server |
| Model connection test fails | Check credential variable, provider, endpoint/model and network access; the presence of a key is not a successful connection |
| OpenAI configuration is required | Save a key in Settings or configure its environment/`.env` fallback, then resubmit the retained draft |
| API-key entry is disabled with a restart notice | Restart the backend with this revision and refresh; older servers do not support credential saves |
| Public search fails while planning works | Research credentials/endpoint are configured separately; inspect the research provider notice and trace |
| RFP remains blocked | Read the specific evidence gap; missing source/applicability is not supplier qualification and cannot be waived by a completion flag |
| New code is not visible | Restart the backend and refresh the browser; compare `/api/health` build identity with the running source |
| Saved form uses old fields | Saved gates retain their pinned schema; a new run adopts a new profile |
| Resume appears duplicated/stale | Reopen History and use the current pending gate; do not replay a failed POST automatically |
| Port already in use | Stop the intended old process or choose another `--port`; do not kill unrelated processes |
| `make check` reports stale bundle | Run `make build-web` after editing UI sources |
| DOM runner is unavailable | Install the development dependency on a machine with registry access; report the check unexecuted until it actually runs |

Do not delete `.data/` as a routine fix: it contains saved requests and approvals. There is no promise that retrying an unavailable source will produce sufficient legal evidence.
