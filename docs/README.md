# Documentation guide

Start with the document that answers your question. Current behavior, requirements, planned work and historical execution evidence have separate owners so they do not become competing descriptions of the project.

## Suggested reading order

| Your goal | Reading path |
|---|---|
| Learn the code from the beginning | [Codebase Walkthrough](CODEBASE_WALKTHROUGH.md) → [Code Reference](CODE_REFERENCE.md) alongside your editor → [Architecture](ARCHITECTURE.md) |
| Run or demonstrate the app | [Setup](SETUP.md) → [Usage](USAGE.md) → [current validation and limitations](PROJECT_REVIEW.md) |
| Review product scope | [Capabilities](CAPABILITIES.md) → [Specification](POC_SPEC.md) → [Project Review](PROJECT_REVIEW.md) → [Roadmap](BUILD_ROADMAP.md) |
| Make a change | [Repository Map](REPOSITORY_MAP.md) → relevant source/reference section → [Acceptance Spec](E2E_ACCEPTANCE_SPEC.md) → [contribution instructions](../CONTRIBUTING.md) |

## Current reference documents

| Document | Owns | Does not establish |
|---|---|---|
| [CODEBASE_WALKTHROUGH.md](CODEBASE_WALKTHROUGH.md) | Beginner-to-deep execution story, data movement, memory, patterns and debugging | A fresh runtime acceptance pass |
| [CODE_REFERENCE.md](CODE_REFERENCE.md) | Source-location/function/callback index, snapshot dated 1 December 2026 | A dynamic call graph or automatically maintained index |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Concise component, trust, state, API and observability contracts | Production security or deployment readiness |
| [REPOSITORY_MAP.md](REPOSITORY_MAP.md) | Directory ownership, canonical paths, compatibility and generated material | A second execution tutorial |
| [SETUP.md](SETUP.md) | Supported local startup, credentials, configuration and check commands | Connectivity merely because a key is saved |
| [USAGE.md](USAGE.md) | Buyer-facing flows, review, recovery and history/export | Legal certainty, real supplier qualification or real distribution |
| [CAPABILITIES.md](CAPABILITIES.md) | Registered capabilities, dependencies, prototypes and explicit gaps | Availability for every request/provider |
| [POC_SPEC.md](POC_SPEC.md) | Functional/non-functional requirements and implementation status | Proof that a requirement has passed acceptance |
| [E2E_ACCEPTANCE_SPEC.md](E2E_ACCEPTANCE_SPEC.md) | Acceptance cases, test mappings and uncovered variants | Live/browser coverage from deterministic tests alone |
| [ENTERPRISE_EVAL_MATRIX.md](ENTERPRISE_EVAL_MATRIX.md) | Fixture scenarios and implemented versus fixture-only coverage | That fixture existence equals runtime support |
| [DATA_FIXTURE_GUIDELINES.md](DATA_FIXTURE_GUIDELINES.md) | Synthetic data authoring, canonical identity and evidence rules | A general document parser or enterprise data connector |
| [PROJECT_REVIEW.md](PROJECT_REVIEW.md) | Latest recorded validation summary, outstanding limitations and documentation review | A new execution of historical checks |
| [GITHUB_HANDOFF.md](GITHUB_HANDOFF.md) | Review/export/publishing instructions | A synchronized export, completed push or verified remote CI |

## Planned work

[BUILD_ROADMAP.md](BUILD_ROADMAP.md) owns priorities and remaining integration/acceptance work. [DECISION_MODELS_PLAN.md](DECISION_MODELS_PLAN.md) owns the proposed TypeSafe/Jev or OpenAI Decisions design, evaluation and rollout. That integration remains unimplemented. Its requirements and future acceptance are FR-19/NFR-19 and E2E-18; there is no measured project speedup or decision-provider setup to enable today.

## Verification evidence

[PROJECT_REVIEW.md](PROJECT_REVIEW.md) keeps concise dated verification summaries, run/build identities, coverage boundaries and unresolved limitations. The [acceptance specification](E2E_ACCEPTANCE_SPEC.md) and [sanitized regression fixtures](../tests/fixtures/README.md) retain the cases needed to understand and check behavior. Separate superseded narrative reports are no longer retained.

Recorded results apply to their stated revisions, not automatically to the latest build. Raw local trace files are not included in a clean export and may not exist in another checkout.

## Maintenance decisions

The 1 December audit removed `IMPLEMENTATION_FLOW.md`: its execution story and source mapping are superseded by the walkthrough/reference, and its useful trace/Hub envelope details now live in Architecture. Incoming repository links were updated. The historical-report folder was subsequently removed after consolidating useful verification summaries and open limitations in Project Review. Superseded rolling status and one-off commit instructions were removed; acceptance cases and regression fixtures remain.

Keep a single owner for each subject. Link to current validation instead of copying its latest test count into setup/roadmap prose. Keep plans out of current-use instructions until implemented. When code changes, update affected reference locations and behavior descriptions, then review them against source and the acceptance map. An export under `artifacts/` is a snapshot, not another source of current documentation.
