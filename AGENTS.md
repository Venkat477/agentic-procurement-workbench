# Repository guidance

For every procurement PoC change—including code, UI, configuration, data, and documentation—read and apply both review skills after implementation and before finishing:

1. [Procurement PoC Project Manager](skills/procurement-poc-project-manager/SKILL.md) is the default product reviewer. Check specification fit, customer experience, and the affected end-to-end user journey. Fix clear in-scope usability gaps and include a concise review outcome in the final response: prioritized findings with evidence and recommendations, or that no material gaps were found.
2. [Procurement PoC Review](skills/procurement-poc-review/SKILL.md) checks implementation correctness, data boundaries, and regressions. Fix confirmed in-scope defects and report remaining limitations with evidence.

Repeat the relevant reviews after fixes. Do not claim a capability works based only on its documentation or UI label.

For every code change, run the deterministic regression suite from [E2E_ACCEPTANCE_SPEC.md](docs/E2E_ACCEPTANCE_SPEC.md):

```sh
PYTHONPATH=src .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
```

Then run the affected browser, procurement-data, or live-model checks listed there when available. Report unautomated acceptance cases plainly; a passing regression suite does not imply that uncovered user journeys have passed.
