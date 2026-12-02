# GitHub handoff and manager review

Repository/folder name: **`agentic-procurement-workbench`**. The Python distribution uses that name; the import package remains `procurement_poc` for compatibility. Repository visibility, licensing and collaborator access are owner decisions.

## Check the target checkout before publishing

The maintained source is the working folder you are editing. `artifacts/agentic-procurement-workbench/` is an export destination and may also contain a separately initialized Git checkout from an earlier handoff. It is **not automatically synchronized** when source or documentation changes. Do not assume its files, branch, remote or publication status are current.

In the intended Git checkout, inspect its identity and changes:

```sh
git rev-parse --show-toplevel
git branch --show-current
git remote -v
git status --short
git diff --stat
git diff --check
```

If the working folder is not a Git repository, use the clean-export workflow below or deliberately copy reviewed changes into the intended checkout, including renamed/deleted paths. Preserve its `.git` history and local configuration. Compare source and destination before treating an older export as the latest build. This documentation audit did not synchronize an export, commit or push.

Run `make check` and `make test-ui` from the actual checkout you intend to publish, using its installed dependencies. Review [Project Review](PROJECT_REVIEW.md) for recorded evidence and remaining acceptance; previous test results do not certify a different copied tree. Include the unimplemented [decision-model plan](DECISION_MODELS_PLAN.md) as planned work, not delivered functionality.

Stage the reviewed changes deliberately. `git add -p` can select tracked edits; add intended new paths explicitly and account for removals/renames. Then inspect staged content:

```sh
git diff --cached --stat
git diff --cached --check
git diff --cached
```

Commit with a message describing the actual staged changes, then push using the verified branch/remote's normal workflow. `*.credentials.json`, temporary `.credential-*` files, `.env`, databases and raw traces must stay out of Git. Do not reinitialize an existing repository or assume that a local commit implies a successful push or remote CI pass.

## Prepare a clean source copy

From the working checkout:

```sh
make build-web
make check
make review-export
```

The exporter creates:

```text
artifacts/agentic-procurement-workbench/
artifacts/agentic-procurement-workbench.zip
```

It includes maintained source, UI assets, synthetic data, sanitized regression fixtures, documentation, review skills and CI configuration. It excludes local databases, credentials, environments, caches, Git history and other generated artifacts. It rejects symlinks and known credential signatures. Existing export destinations are not overwritten; use `scripts/export_review.py --output /path/to/a/new-directory` for a new snapshot.

Inspect the resulting file list and content. The guard does not prove all confidential information, personal data or third-party redistribution concerns have been found. Raw local `.data` files are intentionally absent. Tests/fixtures are retained for regression evidence; public snippets and model claims are not automatically authoritative or licensed for public redistribution.

Move the clean named directory to your preferred development location, or rename the original working directory after stopping its server. Do not copy `.venv` between paths: recreate it and install the project in the new location. Keep local history backups separate from GitHub. If the original working folder is renamed, its `.data` remains local and must continue to be ignored.

## Initialize a new repository only

Use this section only for a new destination without an existing Git repository. Run these from a clean named export directory. Replace `YOUR_GITHUB_USERNAME` with the intended account. Authenticate through the official CLI/browser flow; never paste a token into chat or source files.

```sh
gh auth login --hostname github.com
gh auth status
git init -b main
git add .
git diff --cached --stat
git diff --cached --check
git status --short
git commit -m "Prepare Agentic Procurement Workbench for review"
gh repo create YOUR_GITHUB_USERNAME/agentic-procurement-workbench --private --source . --remote origin --push
```

Before committing, inspect the staged files and content; do not include databases, environments, credentials, private trace exports or source you do not intend to share. Configure your own Git author identity if Git requests it. For an existing repository, inspect the remote/history and use its normal branch/push workflow instead of creating or overwriting another repository.

The commands are handoff instructions, not a claim that authentication, repository creation or a push already occurred. No manager invitation or message is sent by this project or exporter.

## Share with the manager

Once the private repository exists, grant access to the intended manager using the owner's repository access controls and share the repository URL. The manager should begin with README and [current review](PROJECT_REVIEW.md), then inspect [capability boundaries](CAPABILITIES.md), [requirements](POC_SPEC.md), [architecture](ARCHITECTURE.md), [security](../SECURITY.md) and [acceptance](E2E_ACCEPTANCE_SPEC.md).

Review questions:

1. Is the demonstrated endpoint—reviewed RFP plus simulated distribution—the intended PoC scope?
2. Are human gates, evidence gaps and no-match outcomes understandable and acceptable?
3. Are the model-assisted interpretation and deterministic control responsibilities correctly separated?
4. Which enterprise integration is needed first: identity, authorized policy data, real quotes, supplier contact or ERP?
5. Which currently unverified live/browser/crash cases must pass before a demonstration or pilot?
6. Who owns security, data provenance, licensing and operational acceptance before wider deployment?

After push, inspect the actual GitHub Actions results and configure branch protection if desired. Do not add a passing CI badge before there is a real repository/run. API credentials are unnecessary for the deterministic workflow and should not be added to CI merely to make tests run.
