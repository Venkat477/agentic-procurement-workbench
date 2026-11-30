# Current project review and validation

Reviewed **30 November 2026** for the Agentic Procurement Workbench GitHub/manager handoff. This report describes the current source and executed checks. Earlier incident investigations are preserved in [history](history/TRACE_INVESTIGATIONS.md); their test counts, build IDs and live results are historical and do not certify this revision.

## Handoff outcome

The project is named **Agentic Procurement Workbench**, with distribution/repository name `agentic-procurement-workbench` and compatible Python import `procurement_poc`. README now leads to dedicated setup, usage, functional/non-functional scope, capability inventory, architecture diagrams, security, contribution and handoff documents.

Capabilities, public research, HTTP transport, trace memory and UI forms/research rendering have explicit module owners. Shared test doubles live in `tests/support/`. Obsolete aggregate files, Finder metadata and bytecode caches were removed. Runtime state and the local environment were preserved; clean exports exclude them. The [repository map](REPOSITORY_MAP.md) explains retained prototypes, enterprise evaluation data, generated web assets and historical fixtures.

The handoff adds a repeatable clean-directory/ZIP exporter, local documentation/known-token checks and a GitHub Actions definition. These are preparation tools, not proof that a repository was published or CI ran. GitHub CLI is not authenticated in the working environment, and the destination account has not been supplied. No push, collaborator invitation or manager message has occurred. Follow [GitHub handoff](GITHUB_HANDOFF.md) after selecting/authenticating the account.

## Project Manager review

- **High — misleading data-boundary wording, addressed.** The UI previously said requests stayed in the workspace. Configured model and public-research adapters can receive request/context content. The UI now says saved progress is local and configured services receive request content; README, setup and security describe the flows. Evidence: `web/shell.html`, `model_runtime.py`, `web_search.py` and `public_sources.py`.
- **Medium — review material mixed aspirations with working features, addressed.** The original specification included upload and production authentication expectations without a complete implementation-status distinction. Requirements now have explicit status/gap tables; capability inventory covers all 17 registrations, including three disabled prototypes. Upload, actual email/ERP, authentication, legal certainty, general scoring and live-source acceptance are explicitly absent or incomplete.
- **Low — inconsistent spend capability label, addressed.** The buyer label used a different ID from the catalog. `web/buyer-experience.js` now maps `procurement_spend_analyst` correctly.

Reviewed the request → plan approval → typed requirements/recipient confirmation → evidence/result review → final RFP approval → simulated distribution journey, plus no-match and saved-input recovery. The refactor does not remove those gates. No further material gap was found in the inspected source and deterministic journeys after the fixes. **Real-browser rendering, accessibility and current DOM interactions were not validated in this pass.**

## Implementation review

- The before/after catalog comparison found **all 17 contracts unchanged**, including schemas, grants, lifecycle flags and approval metadata.
- AST comparison found **all 18 extracted capability/runtime class bodies unchanged**, both extracted HTTP handlers unchanged, and all three extracted trace-memory functions equivalent apart from class ownership. The graph-wiring module is byte-for-byte unchanged; public capability imports and server entry points remain available.
- Inspected plan review → approval → dispatch → worker → join → post-wave gate → outcome review → clarification/replan/finalization, and restored approval paths. The full suite exercises upstream/unrelated completion in either order, held/failed/empty fan-out, stale generations and resumes, changed-plan approval, and exact simulated distribution after final approval. These are controlled scheduling/checkpoint executions, not process-crash or remote-action guarantees.
- Export tests prove exclusion of local data even under maintained directories, rejection of symlinks/known token signatures before export, non-overwriting behavior, unchanged source content and ZIP inventory. Link checks reject missing/nonportable local Markdown targets.

No additional confirmed implementation regression remained in the inspected and tested paths. Broad dependency ranges, absent production identity/retention/redaction, process-local ownership and unverified external integrations remain disclosed limitations; this cleanup does not implement those systems.

## Executed validation

| Check | Result / boundary |
|---|---|
| Required deterministic suite | **163 passed** on Python 3.13 with `-W error::ResourceWarning`; temporary stores and model/search doubles |
| `make check` | Passed: regressions, data, bundle parity, source JavaScript syntax, local Markdown files and known credential signatures |
| Clean-directory relocation | **163 tests plus all `make check` supporting checks passed again** from an exported directory outside the original checkout, using the existing Python dependencies. This is source/path portability evidence, not a fresh dependency-install or browser test. |
| Procurement fixtures | **16 vendors, 16 quotes, 67 history rows, 500 spend rows** validated |
| Preserved fixture content | All **28 pre-existing data files and 17 trace fixtures** match the before-cleanup source backup; inventory/provenance READMEs were added |
| Structural compatibility | 17 catalog entries and 18 extracted class bodies unchanged; graph wiring unchanged |
| DOM interactions | **Not run**: Happy DOM unavailable; dependency installation failed with `ENOTFOUND registry.npmjs.org` |
| Real browser | **Not run**: browser inventory reported its access host unavailable |
| Intended local HTTP process | Health request to `127.0.0.1:8000` could not connect; no running build/restart verified |
| Live model / fresh public research | No fresh end-to-end acceptance in this handoff. Earlier attempts and recorded successes/failures are historical; no current live-success claim |
| Fresh dependency installation / GitHub CI | Not verified; no authenticated GitHub remote and registry access unavailable |

`make check` uses the exact required deterministic command:

```sh
PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

## Remaining priorities

1. **High — live demonstration acceptance:** run the intended model/search and real-browser cases, verify the process build, and inspect legal/source interpretation and recovery. Earlier failed traces remain regression evidence, not proof of a successful live retry.
2. **High before network/multi-user deployment — security and operations:** add authenticated identity, enforce tenant scope, protect/redact stored data, define retention, and validate external-action idempotency and crash recovery. The current local PoC does not meet these requirements.
3. **Medium — reproducible sharing:** authenticate the personal account, inspect the clean export, publish privately, run the supplied CI, and decide dependency locking and licensing. No complete transitive lockfile or deployment image is provided.

Source/fixture signature checks are not a complete secret, personal-data or licensing audit. No buyer checkpoints, model settings, saved approvals or supplier records were changed for this handoff.
