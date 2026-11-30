# Security and data handling

This is a single-user, local proof of concept. It has **no authentication, production RBAC or authenticated tenant boundary**. Keep it bound to `127.0.0.1`; do not expose the API or history to an untrusted network. A private GitHub repository does not make a running server secure.

## What leaves the machine

| Destination | Data / behavior |
|---|---|
| Configured LLM service | Relevant request/context, permitted catalog, plans, selected results and evidence used for planning/review/research |
| OpenAI or Tavily public search | Model-planned public queries; prompts instruct minimization but do not provide comprehensive data-loss prevention |
| Public websites | Credential-free HTTP reads for selected source URLs; public-address, redirect and size checks apply |
| Optional remote Agent Hub | Catalog requests and capability invocation inputs, with the configured Hub credential |
| Optional provider/SDK tracing configured externally | Depends on the operator's environment; this project does not implement a comprehensive external tracing/redaction policy |

Public search is configured separately from the workflow model. Running a local model or setting a custom model base URL does not automatically keep research offline. No supplier email, portal message, payment, purchase order or ERP write is implemented.

## What stays on disk

Local SQLite files can contain requests, confirmed requirements, model prompts/responses, tool payloads, retrieved excerpts, vendor information, approvals, model settings and role profiles. Normalized sample quotes retain source text/evidence. Databases are not application-encrypted and have no automatic retention policy. Browser conversation IDs identify records; they do not authenticate access. Traces are developer evidence, not a redacted audit export.

Model snapshots and SQLite model settings store an environment-variable name, not the API-key value. **Settings → OpenAI API key** explicitly saves a shared local-app key to a separate `*.credentials.json` file beside the checkpoint database. Writes are atomic with owner-only `0600` permissions; the file is unencrypted and is not an OS keychain or per-user vault. The UI clears the input after submission and never reads the saved value back. Public configuration returns presence/source only; credentials are resolved at call time outside workflow state, prompts and trace exports. OpenAI model errors are sanitized to avoid provider key echoes. The saved file and temporary credential files are excluded from Git and clean exports.

Resolution is saved OpenAI key, then server environment, then literal credential entries in the working-directory `.env`. Removing a saved key restores fallback. The app remains unauthenticated: anyone with access to this local API can replace the shared key. Free-form request/context, provider options, endpoint URLs and profile descriptions are not secret stores and may be persisted or traced. Do not put secrets there. The operating system, model provider and any optional remote Hub have their own security responsibilities.

## Planned decision-provider boundary

The immediate [TypeSafe / Jev or OpenAI Decisions plan](docs/DECISION_MODELS_PLAN.md) is **not integrated**. Enabling a future adapter will send selected request/evidence content to its configured provider, requiring explicit setup, data minimization and review of that provider's data handling. TypeSafe credentials must be separate from OpenAI credentials and excluded from model inputs, checkpoints, traces and exports. Decision confidence cannot grant permissions, authorize supplier actions, waive policy/evidence or replace buyer approval. Any fallback must retain those boundaries. These are implementation requirements, not additional safeguards delivered by this documentation update.

## Implemented safeguards and limits

- Catalog-controlled schemas, tool grants, scope and lifecycle flags; editable role guidance cannot grant tools or enable prototypes.
- Plan approval before work; typed input/result gates; final approved document/recipient matching and receipt-backed completion.
- Current-generation failure/dependency checks and guarded same-process resume. Multiple processes and legacy tokenless callers are not fully protected against stale/competing decisions.
- External content is treated as evidence in prompts; it must not alter grants, scope or approval rules. This is not a proof against all prompt injection or malicious registered Python runtimes.
- Public page retrieval checks addresses and redirects, sends no credentials, and bounds time/body size. It is not a general-purpose crawler or sandbox.
- Source membership/quote checks reject invented provenance. They do not prove authority, applicability, legality, clinical safety or supplier qualification.
- The local server bounds request bodies, but lacks production rate limits, CSRF/session controls, hardened deployment, centralized monitoring and an independent security assessment.

## Sharing this repository

Use the clean source export or inspect Git's candidate file list. Exclude `.data/`, virtual environments, `.env` secrets, keys, personal configuration, logs and raw trace exports. `.gitignore` helps prevent accidental additions; it cannot remove already committed secrets from history.

`scripts/check_repository.py` and `scripts/export_review.py` use an explicit source inventory and detect several known credential signatures without echoing values. They are **not** comprehensive PII, confidential-business-data, copyright/license or entropy scanners. Sanitized regression fixtures retain public source excerpts, test requests and deliberately erroneous model claims. Review their appropriateness before wider redistribution.

If a credential is exposed, revoke/rotate it with its provider and assess any repository/history exposure. Removing a file from the latest commit alone is not remediation. No public vulnerability reporting contact or security response SLA has been established; for a private manager review, report findings privately to the repository owner and avoid including secret values in issues.

## Before any operational deployment

Implement authenticated identity, tenant-derived authorization at every data/tool boundary, safe trace redaction/retention, encrypted storage/backups, distributed mutation ownership, durable external-action idempotency, endpoint hardening and a threat-model/security review. Validate provider data handling and enterprise policies. These are backlog requirements, not hidden features of the PoC.
