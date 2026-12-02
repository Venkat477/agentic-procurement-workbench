# Agentic Procurement Workbench

**A proof of concept for procurement workflows combining LLM planning, registered capabilities, deterministic evidence checks, and human approval.**

A buyer describes an outcome in chat. The application proposes a dependency graph, asks the buyer to approve it, executes permitted steps, and revisits the plan when information or evidence is missing. Source evidence, exceptions, approvals and the final outcome remain reviewable.

**This is a local demonstration, not a production procurement platform.** Supplier outreach is simulated. No supplier email, purchase order, payment, award or contract execution occurs. The local server has no sign-in or production tenant isolation. Use synthetic or non-sensitive requests.

## Start here

The [documentation guide](docs/README.md) explains the reading order and separates current reference, planned work and historical evidence.

| Reader | Suggested reading |
|---|---|
| Manager / product reviewer | This README → [capabilities and gaps](docs/CAPABILITIES.md) → [current review and validation status](docs/PROJECT_REVIEW.md) |
| Person running a demo | [Setup and configuration](docs/SETUP.md) → [example requests](#try-example-requests) → [usage and recovery](docs/USAGE.md) |
| First-time code reader | [A request's journey through the code](docs/CODEBASE_WALKTHROUGH.md) → [file/function reference](docs/CODE_REFERENCE.md). Start with the story; use the reference to open individual definitions. |
| Engineer / architect | [Architecture and diagrams](docs/ARCHITECTURE.md) → [code walkthrough](docs/CODEBASE_WALKTHROUGH.md) → [repository map](docs/REPOSITORY_MAP.md) |
| Requirements / security reviewer | [Functional and non-functional requirements](docs/POC_SPEC.md) → [security](SECURITY.md) → [acceptance coverage](docs/E2E_ACCEPTANCE_SPEC.md) |
| Contributor / repository owner | [Contribution workflow](CONTRIBUTING.md) → [GitHub handoff](docs/GITHUB_HANDOFF.md) |

## Supported journeys

The planner selects registered capabilities. These are supported journeys, not hard-coded graph sequences.

| Path | Inputs and behavior | Meaning of the outcome |
|---|---|---|
| **Sample laptop sourcing** | Confirm synthetic SOP requirements; discover sample suppliers; extract seeded JSON/CSV/text quotes in parallel; calculate eligibility, cost and ranking; review a shortlist and RFP | Comparison against controlled fixtures, followed by simulated distribution. No real supplier availability or qualification is established. |
| **Public research to RFP** | Research requirements, confirm scope, discover invitation candidates, review compliance applicability, prepare an RFP, approve exact recipients | A proposal request to unqualified candidates. It does not compare actual bids, verify certificates or qualify suppliers. |

The generic path has a versioned clinical sample logistics intake profile. Other categories use model-derived questions. Clinical examples are not protocol recommendations or evidence that handling conditions are safe. Local historical spend and structured buyer-supplied quote intake are also available within their declared scopes.

There are **17 registered capabilities, including three planner-disabled prototypes** for SQL analysis, memory compaction and offline ingestion. Their presence is not proof of connected functionality. [Capabilities](docs/CAPABILITIES.md) lists every entry, its dependencies and limits.

## What makes it agentic

- **Goal-driven planning:** the LLM defines an outcome and observable criteria, then selects permitted catalog agents.
- **Typed contracts:** schemas, versions, grants and approval metadata constrain selection and execution. Invented agents and invalid references are rejected.
- **Dependency-aware execution:** independent work can run concurrently; fan-out creates one task per input; joins wait for complete current-generation results.
- **Human decisions:** plans and changed plans require approval. Registered gates confirm requirements, recipients, shortlists and final RFPs.
- **Outcome review:** each execution wave can lead to continuation, clarification, input revision, replanning or stopping. Repeated replanning reaches a continue/stop checkpoint.
- **Evidence-backed completion:** a model's completion claim cannot substitute for approvals, current outputs or per-recipient distribution receipts.
- **Persistent context:** SQLite checkpoints support resume; history exposes model/tool activity, timing, available usage and failures. Bounded conversation memory is not long-term user memory.

```mermaid
flowchart LR
    Request[Buyer request] --> Plan[LLM proposes permitted graph]
    Plan --> Validate[Validate contracts and bindings]
    Validate --> Review{Buyer approves plan?}
    Review -->|Yes| Work[Execute ready work]
    Review -->|No| Stop[Stop without execution]
    Work --> Gate[Required input or result approval]
    Gate --> Assess[Review outcome and evidence]
    Assess -->|Approved work remains| Work
    Assess -->|Missing fact| Clarify[Ask buyer or revise input]
    Clarify --> Plan
    Assess -->|Different work needed| Plan
    Assess -->|Endpoint evidenced| Finish[Report outcome]
```

The LLM selects and interprets. Application code owns arithmetic, validation, scheduling, provenance checks and approval enforcement. Buyers own business inputs and approval decisions. Legal/source interpretation remains imperfect model-assisted research and needs review.

## Immediate planned work: decision models

**P0 / next implementation priority:** integrate **TypeSafe / Jev or OpenAI Decisions** to speed up decision and classification tasks across the project. Inventory every task, covering request/category routing, capability relevance, requirement and evidence classification, supplier roles, and workflow outcome/recovery decisions; migrate suitable bounded judgments through a common provider interface.

This integration is **planned, not implemented**. Select providers using measured latency, accuracy and cost, with explicit abstention and fallback to the existing model path. Deterministic calculations, evidence checks and buyer approvals remain enforced by application code. No speed improvement is claimed until procurement benchmarks establish it. See the [decision-model integration plan](docs/DECISION_MODELS_PLAN.md) and [roadmap](docs/BUILD_ROADMAP.md).

## Quick start

Use a source checkout with **Python 3.11+**; Python 3.13 is the locally exercised environment. Node.js is needed for JavaScript/DOM checks, not to serve the application; CI specifies Node 24.

```sh
cd agentic-procurement-workbench
python3 -m venv .venv
.venv/bin/python -m pip install -e .
make run
```

Open **http://127.0.0.1:8000**, save your key under **Settings → OpenAI API key**, then use **Workflow model configuration → Save and test**. The configurable default workflow model is `gpt-4.1-mini`. Interactive planning requires a compatible structured-output model and reachable service, including for the sample laptop journey. **Settings → Web research** explains Tavily key setup and shows the active search provider's credential status.

OpenAI credentials use **saved Settings key → server environment → `.env`**. Without a key, a new OpenAI request stops before planning with an “OpenAI configuration is required” message and a Settings action; the draft is retained. Saved keys are shared by this local app, stored in a separate unencrypted file with owner-only permissions, and excluded from traces/Git/export. Credential values can fall back to `.env` in the server's working directory; other settings in [.env.example](.env.example) still need shell exports. Saved model settings override shell defaults after initialization. [Setup](docs/SETUP.md) covers providers, search, storage and troubleshooting.

## Workspace controls

| Screen | Getting started |
|---|---|
| Chat | Click a welcome example or enter your requirement. Review the proposed plan before agents run; confirmation forms collect missing details. The composer uses plain language, with no advanced JSON tab. |
| Navigation | Collapse or expand the fixed sidebar; its preference survives reload. Chat messages, review cards and the composer share the same content width. |
| Settings | Save/replace/remove an OpenAI key, configure the workflow model and use **Save and test**. Web research shows the active provider and credential source; Tavily still requires its own environment/`.env` key. |
| History | Reopen a saved request or use **Copy entire conversation trace** for a selected/pasted conversation ID. Export includes all persisted runs and full event payloads, with a manual-copy fallback. Review sensitive contents before sharing. |

After updating the code, restart the backend and refresh the browser. An older backend disables OpenAI key entry with a restart notice. [Usage](docs/USAGE.md) explains recovery and full trace export.

## Try example requests

After setup, open **Chat**, choose **New conversation**, and click an example card to start planning, or enter your own requirement. The same example requests are listed below for copying. Start with laptops to explore the sample quote comparison; packaging and clinical logistics use public research and also need a configured search provider. See [Setup](docs/SETUP.md) for search configuration.

### 1. Developer laptops — sample quote comparison

```text
Source 500 developer laptops for Hyderabad & Bangalore delivered within 30 days
```

Review the proposed hardware requirements and supply missing CPU, operating-system or other specifications in the confirmation form. The app compares synthetic quotes, explains costs and exclusions, and presents a shortlist for review. A no-match result is valid; review the reasons before revising requirements.

### 2. Custom packaging — supplier research and quotation request

```text
Request quotes for 2 million custom-printed eco-friendly e-commerce shipping boxes across multiple sizes delivered to regional warehouses in India, with FSC certification and max 10-day replenishment lead time.
```

Have dimensions, quantities by size, warehouse locations, printing needs and your definition of “eco-friendly” ready. Include those details in your request where possible, then review the generated confirmation form. This path researches invitation candidates and prepares an RFP/RFQ; it does not collect or score actual packaging bids.

**Known limitation:** a recorded live run of this prompt stopped during requirements evidence validation. Controlled workflow tests cover this scenario, but a successful live end-to-end run is not established. If this happens, use **Retry this step with saved details** or **Stop request**; retry may still fail, and you do not need to weaken your requirements.

### 3. Clinical sample logistics — service requirements and RFP

```text
Source temperature-controlled clinical trial sample logistics across hospital sites in India with real-time IoT temperature telemetry, GDP certification, and < 24-hour excursion replacement.
```

Supply study-approved sample types, transport temperatures, pickup/destination routes, volume and pickup frequency, and contract duration. The app uses a dedicated intake form, researches invitation candidates, and prepares an RFP for review. Example handling conditions are not protocol recommendations, and supplier certifications remain unverified.

For each request, **approve the plan → confirm requirements → review the shortlist or select invitation recipients → approve the final RFP and exact recipients**. Completion means **simulated distribution**; no supplier email, order or payment occurs. Live model/search results can require clarification or remain blocked by evidence gaps. [Usage and recovery](docs/USAGE.md) explains how to continue with saved details.

## Architecture

```mermaid
flowchart TB
    UI[Vanilla browser UI] <-->|JSON and SSE| HTTP[Local Python HTTP server]
    HTTP --> Supervisor[Application supervisor]
    Supervisor --> Graph[LangGraph workflow engine]
    Graph <-->|Catalog and versioned calls| Hub[Local Hub or remote adapter]
    Graph <-->|Structured planning and review| LLM[Configured model provider]
    Hub --> Local[Sample agents and deterministic tools]
    Hub --> Research[Requirements / supplier / RFP research]
    Research --> Search[OpenAI or Tavily and bounded page retrieval]
    Local --> Fixtures[Synthetic quotes / history / spend]
    Local --> Simulation[Approved simulated distribution]
    Graph <--> Checkpoints[(Checkpoints and settings)]
    HTTP --> Traces[(Local traces and history)]
```

One async event loop serves the threaded HTTP transport. The graph is domain-independent; procurement rules live in capabilities and helpers. The local Hub binds fixed tools to agents. A remote Hub transport exists, but no remote server or live remote acceptance proof is included. [Architecture](docs/ARCHITECTURE.md) details ownership, trust boundaries and resume behavior.

## What is possible, partial and unavailable

| Area | Current boundary |
|---|---|
| SOP / MSA | Local sample snippets and rules; no enterprise document retrieval service. |
| Quotes | Seeded JSON/CSV/labelled text and registered structured quotes; no general upload, PDF/OCR or spreadsheet ingestion. |
| Evaluation | Deterministic laptop checks, disclosed weights, FX/tax assumptions, history and TCO; no universal bid scoring. |
| Public research | Real adapters exist; external availability and source quality vary. Summaries and URLs alone are not source evidence. |
| Compliance | Source-ID/quote provenance and unresolved-gap guards; no deterministic legal entailment, exhaustive coverage or certificate verification. |
| Discovery | Candidates and scope evidence; no confirmed capacity, inventory or lead-time guarantee. |
| Distribution | Local simulation to approved recipients; no email, portal, purchase order or ERP write. |
| Memory | Bounded conversation context and receipt-backed results; no authenticated cross-user preference store. |
| Security | Contract/grant and public-fetch controls; no authentication, production RBAC, encrypted store, comprehensive redaction or tenant isolation. |
| Operations | Single-process server and SQLite; no HA, distributed resume lock, production action-idempotency guarantee, load benchmark or availability SLA. |
| Observability | Local events, available usage and optional cost estimates; no Langfuse/OpenTelemetry integration or guaranteed cost accounting. |

**Validation boundary:** [Project Review](docs/PROJECT_REVIEW.md) is the current evidence summary. The 2 December pass exercised regular, edge and negative browser cases, corrected three defects, and rechecked the fixes on the restarted build. Laptop sourcing completed; clinical and packaging research remained blocked on compliance evidence. Broader crash recovery, credential save/remove, physical mobile devices/accessibility and remote integrations remain incomplete. The review lists exact builds, runs and unresolved research-interpretation issues.

## Requirements and assumptions

The [product specification](docs/POC_SPEC.md) separates functional requirements, non-functional requirements, assumptions, implemented safeguards and production gaps. Core assumptions:

1. A trusted person runs a **single local process** with non-sensitive data.
2. The model supports structured contracts; a provider label does not prove compatibility.
3. Research needs credentials, network access and usable public text. API usage can incur charges; no application spending cap exists.
4. Buyers confirm missing facts. Websites cannot establish private site ownership or a complete organization inventory.
5. Procurement datasets are synthetic. Recorded public statements are unverified evidence, not fixture truth.
6. PoC approval is not authenticated corporate authorization, legal advice, qualification or a signature.

`.data/` can contain requests, prompts/responses, source text and supplier information. Configured providers receive relevant request/context data. Keep databases, secrets and environments out of Git; [security](SECURITY.md) explains actual flows and missing controls.

## Verification and development

```sh
make check
```

This runs deterministic Python regressions, fixture consistency, generated bundle parity, source JavaScript syntax and repository link/known-secret checks. It needs no live model credentials. Optional DOM interactions:

```sh
npm install --ignore-scripts --no-audit --no-fund
make test-ui
```

Happy DOM is development-only. DOM checks do not prove browser layout or live services. The [GitHub workflow](.github/workflows/check.yml) runs checks without API secrets; its presence is not evidence of a successful GitHub run. Dependencies have version bounds, but no complete committed transitive lockfile or reproducible deployment image exists yet.

Edit UI sources and `web/shell.html`, then run `make build-web`. The generated `web/index.html` is intentionally committed so the app can serve it immediately.

## Repository layout

```text
src/procurement_poc/
  workflow/             Planning, execution and human-review subpackages; lifecycle contracts
  catalog/              Capability models, scope, Hub, registrations and tool grants
  agents/               Sample capabilities and disabled prototypes
  procurement_research/ Shared research, intake, suppliers and final RFP
  server/               HTTP/SSE routes and async loop ownership
  tools/                Deterministic adapters and restricted facades
  supervisor.py         Application boundary
  webapp.py             Compatible server entry point
  domain/               Procurement rules, research contracts and RFP evidence
  integrations/         Model invocation, search and public source retrieval
  storage/              Checkpoints, traces, quotes, settings and credentials
  dynamic_graph.py      Stable runner and explicit planning dependency wiring
  runtime_identity.py   Build identity and local run ownership
  _compat.py            Lazy compatibility for previous Python module paths
web/                    UI modules, stylesheet, template and generated bundle
data/                   Synthetic runtime and enterprise-evaluation fixtures
tests/                  Regressions, trace cases, shared support and DOM checks
scripts/                Build, validation and clean review export
docs/                   Scope, setup, architecture, acceptance and evidence
skills/                 Required product and implementation review instructions
```

The import name `procurement_poc` remains for compatibility; the distribution/repository name is `agentic-procurement-workbench`. [Repository map](docs/REPOSITORY_MAP.md) explains retained files and cleanup.

## Sharing and license

`make review-export` creates a named directory and ZIP under ignored `artifacts/`. An explicit inventory excludes databases, environments, Git history, credentials and caches; known token signatures and symlinks stop export. This is a guard, not a complete sensitive-data or licensing audit. See [GitHub handoff](docs/GITHUB_HANDOFF.md).

No project license has been selected. Keep the initial manager-review repository private; the owner should decide licensing and review source/fixture redistribution before public release. Sharing code does not imply production readiness or complete acceptance.
