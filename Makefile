.PHONY: infra-up infra-down backend-install backend-dev worker-dev frontend-install frontend-dev db-upgrade db-migrate backend-test frontend-test e2e-test lint format

PY := .venv/bin/python
PIP := .venv/bin/pip

infra-up:
	docker compose up -d postgres redis minio

infra-down:
	docker compose down

backend-install:
	python3 -m venv .venv && .venv/bin/pip install --upgrade pip && .venv/bin/pip install -e "backend[dev]"

backend-dev:
	$(PY) -m uvicorn app.main:app --reload --port 8000 --app-dir backend

worker-dev:
	cd backend && ../.venv/bin/python -m celery -A app.tasks.celery_app worker --loglevel=INFO

frontend-install:
	cd frontend && npm install --no-audit --no-fund

frontend-dev:
	cd frontend && npm run dev

db-migrate:
	cd backend && ../$(PY) -m alembic revision --autogenerate -m "$(m)"

db-upgrade:
	cd backend && ../$(PY) -m alembic upgrade head

backend-test:
	cd backend && ../$(PY) -m pytest -q

frontend-test:
	cd frontend && npm run build

e2e-test:
	cd frontend && npx playwright install chromium && npx playwright test

lint:
	.venv/bin/ruff check backend

format:
	.venv/bin/ruff format backend
