# Recorded regression cases

The `trace_*.json` files are bounded regression inputs derived from earlier PoC failures, with synthetic/sanitized buyer or recipient details where needed. They retain the model behavior that caused the failure: invalid references, missing evidence, premature completion, misunderstood requirements or recovery problems.

They are **test inputs, not passing live traces or verified legal/supplier facts**. Public research cases contain source URLs/excerpts and model-generated claims; generated summaries are not original source quotations. IDs are kept where tests need stable reference and provenance behavior.

The corresponding `tests/test_*.py` files are the executable assertions. The [acceptance specification](../../docs/E2E_ACCEPTANCE_SPEC.md) connects recorded incidents to regression requirements; [current review](../../docs/PROJECT_REVIEW.md) summarizes recorded verification and its limits. Local raw trace databases and ephemeral probe logs are not distributed.

Before adding a fixture, remove credentials, private context, patient/personnel details, real internal site identities and private recipient data. Keep only the evidence needed to reproduce the defect. Do not infer that all third-party source content is safe or licensed for unrestricted redistribution simply because a URL is public.
