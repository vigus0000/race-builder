ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
PY := .venv\Scripts\python.exe
else
PY := .venv/bin/python
endif

.PHONY: dev dev-be dev-fe test test-be test-fe gen-types

dev:
	$(MAKE) -j2 dev-be dev-fe

dev-be:
	cd backend && $(PY) -m uvicorn app.main:app --reload --port 8000

dev-fe:
	cd frontend && npm run dev

# -k: run both suites even if the first one fails; the exit code stays non-zero.
test:
	$(MAKE) -k test-be test-fe

test-be:
	cd backend && $(PY) -m pytest --cov=app --cov-report=term-missing

test-fe:
	cd frontend && npm test

# Writes frontend/src/api/types.ts from the backend OpenAPI document.
gen-types:
	cd backend && $(PY) -m app.gen_types
