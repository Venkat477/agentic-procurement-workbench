# Data inventory and provenance

The procurement records under this directory are **synthetic demonstration data**. Vendor identities, offers and transaction values are fixtures, not connected supplier records or market quotes.

| Location | Contents | Consumer or purpose |
|---|---|---|
| [Quote manifest and source files](sample_vendor_quotes/manifest.json) | Manifest plus 16 JSON/CSV/labelled-text offers | [Quote repository](../src/procurement_poc/storage/quote_repository.py): local discovery, extraction and normalization; selected according to scope/regions |
| [Vendor directory and history](sample_vendor_history/vendor_history.json) | 16 canonical vendors and 67 history transactions | [Demo tool loader](../src/procurement_poc/tools/runtime.py) and [supplier tools](../src/procurement_poc/tools/suppliers.py): identity, discovery and history metrics |
| [Spend transactions](enterprise_eval/spend/approved_and_draft_pos_500.csv) | 500 synthetic PO rows, 12 columns | [Historical-spend tool](../src/procurement_poc/tools/spend.py): approved rows filtered by supplied tenant, vendor and category |
| [Wide spend schema](enterprise_eval/spend/schema_500_columns.json) | 500 column definitions | TC-05 evaluation input and vendor-data validation; the prototype schema pruner does not load it. Separate from the 500-row CSV |
| [Scenario manifest](enterprise_eval/scenarios.json) | TC-01 through TC-16 inputs, targets and gaps | Evaluation catalog for maintainers; the application does not use TC IDs to select agents or quote files |
| `enterprise_eval/inputs/` | Synthetic SQL error and competing-resume events | TC-07 / TC-12 design inputs; not a live database response, scheduler or restorable checkpoint |
| `enterprise_eval/memory/` | Dialogue, twelve-turn outline and preference example | TC-09 / TC-10 / TC-11 evaluation inputs; not automatically imported conversation history or user preferences |
| `enterprise_eval/rag/` | Three synthetic document/ACL records | TC-08 retrieval-fallback target; the local policy adapter does not load this index |
| `enterprise_eval/security/` | Tenant-scoping and injection example | TC-13 desired security contract and identity validation; not evidence of authenticated tenant isolation |

The [enterprise evaluation matrix](../docs/ENTERPRISE_EVAL_MATRIX.md) distinguishes runtime, partial and fixture-only coverage. These files are retained deliberately, not counted as working enterprise integrations. [Fixture guidelines](../docs/DATA_FIXTURE_GUIDELINES.md) define identities, evidence, missing values and scenario conventions.

## Reading the scenarios

Fixture paths in `enterprise_eval/scenarios.json` are relative to that file. `expected` describes the desired outcome, including work that remains unimplemented. `gap` describes the current boundary; neither a populated fixture nor a status value is a test result.

- `local_fixture_supported`: the local implementation supports the specified known fixture forms, with the stated limits.
- `partial_runtime`: part of the scenario exists, but the full expected behavior or its acceptance coverage is incomplete.
- `fixture_only_runtime_gap` / `runtime_gap`: the full scenario remains unavailable; individual prerequisites may exist.

For example, same-conversation trace memory exists, but the split-award scenario is not end-to-end covered. Resume guards reject overlapping/stale decisions, but do not implement the fixture's idempotent success response. The twelve-turn outline contains small payload placeholders; it is not a context-size benchmark. Current execution evidence belongs in [Project Review](../docs/PROJECT_REVIEW.md) and [E2E Acceptance](../docs/E2E_ACCEPTANCE_SPEC.md).

## Keeping the fixtures clean

Run `PYTHONPATH=src .venv/bin/python scripts/validate_vendor_data.py` from the repository root for canonical identity, transaction, spend and schema checks. It does not run every enterprise scenario or prove live-service behavior.

Keep the incomplete, noncompliant and adversarial quote cases: they exercise missing-data handling, exclusions and source trust. The revision snippets inside offers are intentional source variation. Keep expected outcomes in the scenario manifest, outside quote files consumed by runtime agents.

Do not replace synthetic files with private enterprise exports and then publish them. Runtime normalized records are written to ignored `.data/`, not this directory; conversation history and checkpoints also belong to `.data/`. Cleaning these fixtures is separate from deleting saved buyer state.
