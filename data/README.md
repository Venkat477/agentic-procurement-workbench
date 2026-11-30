# Data inventory and provenance

The procurement records under this directory are **synthetic demonstration data**. Vendor identities, offers and transaction values are fixtures, not connected supplier records or market quotes.

| Directory | Contents | Runtime use |
|---|---|---|
| `sample_vendor_quotes/` | Manifest plus 16 JSON/CSV/labelled-text offers | Local discovery and normalization; selected according to scope/regions |
| `sample_vendor_history/` | 16 canonical vendors and 67 history transactions | Local history metrics and score context |
| `enterprise_eval/spend/approved_and_draft_pos_500.csv` | 500 synthetic PO rows | Registered local historical-spend capability |
| Remaining `enterprise_eval/` files | Wide schema, memory, security, retrieval and race scenarios | Explicit acceptance/prototype fixtures; many are not connected runtime integrations |

The [enterprise evaluation matrix](../docs/ENTERPRISE_EVAL_MATRIX.md) distinguishes runtime, partial and fixture-only coverage. These files are retained deliberately, not counted as working enterprise integrations. [Fixture guidelines](../docs/DATA_FIXTURE_GUIDELINES.md) define identities, evidence, missing values and scenario conventions.

Run `.venv/bin/python scripts/validate_vendor_data.py` from the repository root. Do not replace synthetic files with private enterprise exports and then publish them. Runtime normalized records are written to ignored `.data/`, not this directory.
