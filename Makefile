PYTHON ?= .venv/bin/python
export PYTHONPATH := src
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: run build-web test test-ui check review-export

run:
	$(PYTHON) -m procurement_poc.webapp

build-web:
	$(PYTHON) scripts/build_web.py

test:
	$(PYTHON) -W error::ResourceWarning -m unittest discover -s tests -v

test-ui:
	node --test tests/ui/buyer_experience.mjs

check: test
	$(PYTHON) scripts/validate_vendor_data.py
	$(PYTHON) scripts/build_web.py --check
	$(PYTHON) scripts/check_repository.py
	@for script in web/*.js; do node --check "$$script" || exit 1; done

review-export:
	$(PYTHON) scripts/export_review.py
