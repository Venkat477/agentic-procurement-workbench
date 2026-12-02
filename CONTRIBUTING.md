# Contributing and reviewing

Start with [README](README.md), [requirements](docs/POC_SPEC.md), [architecture](docs/ARCHITECTURE.md) and [capability boundaries](docs/CAPABILITIES.md). Keep a change tied to a concrete buyer journey or confirmed defect.

## Implementation boundaries

- Put business rules in registered capabilities/domain helpers; keep `dynamic_graph.py` and `workflow/` domain-independent.
- Preserve fixed schemas, tool grants, request scope and approval metadata. Role descriptions must not become an authorization mechanism.
- Preserve public imports from `procurement_poc.agents`, `procurement_poc.procurement_research` and `procurement_poc.webapp` when reorganizing internals.
- Do not weaken evidence/approval checks to make a model response pass. Preserve unknown values, exact confirmed constraints and supplier qualification limits.
- Use synthetic fixtures and sanitized recorded failures. Do not commit local state, keys, raw trace dumps or private buyer data.
- Keep deterministic model/search doubles in `tests/support/` when shared. A scripted response verifies controller/domain behavior, not live model quality.
- Edit maintained UI modules/template; regenerate `web/index.html`. The bundle is intentional, not an unused duplicate.

## Required checks

The immediate planned TypeSafe / Jev or OpenAI Decisions integration must follow the [decision-model plan](docs/DECISION_MODELS_PLAN.md) and future [E2E-18 checks](docs/E2E_ACCEPTANCE_SPEC.md#e2e-18--decision-model-routing-planned). Inventory all decision/classification sites, keep deterministic/approval controls authoritative, and require measured task-level quality and latency before activation. A new provider or model label alone is not evidence of a faster or equivalent workflow.

```sh
make build-web
make check
```

The mandatory suite is:

```sh
PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

For affected UI flows, install the development dependency and run `make test-ui`. Follow the change-specific browser, procurement-data and live-model checks in [E2E Acceptance](docs/E2E_ACCEPTANCE_SPEC.md). Record a skipped/unavailable check plainly. A green deterministic suite is not a live/browser acceptance result.

Every change also requires the [Project Manager review](skills/procurement-poc-project-manager/SKILL.md) and [implementation review](skills/procurement-poc-review/SKILL.md) in [AGENTS.md](AGENTS.md). Fix confirmed in-scope findings and repeat the relevant review. The repository-level required checks take precedence over a review skill's generic restriction on running tests.

The [CI definition](.github/workflows/check.yml) runs deterministic/data/asset/repository checks on Python 3.11 and 3.13, plus DOM checks on 3.13, using Node 24 and no API secrets. It requires internet access to install dependencies. The action references follow the official [checkout](https://github.com/actions/checkout), [setup-python](https://github.com/actions/setup-python) and [setup-node](https://github.com/actions/setup-node) usage. Remote run status and branch protection must be verified after publishing; they are not inferred from this file.

## Review evidence

Describe the trigger, behavior before/after, relevant contract/domain boundaries, tests actually run and remaining acceptance gaps. Update the current review/status documents when supported behavior changes. Keep concise dated verification summaries in `docs/PROJECT_REVIEW.md` and regression assertions/fixtures in `tests/`; avoid a separate archive of superseded narrative reports. Do not present an old passing count or ephemeral local log as current proof.

Avoid purely cosmetic splits of cohesive modules. Split at responsibilities such as planning, persistence, evidence interpretation, transport and presentation. Compare the catalog when reorganizing capabilities and rerun lifecycle tests whenever imports, scheduling or resume paths could be affected.

There is no selected project license or published support policy. Coordinate those decisions with the repository owner before opening public contributions or releasing the code.
