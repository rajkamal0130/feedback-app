# FeedbackHub - common tasks
COMPOSE     := docker compose -f docker-compose.yml
COMPOSE_DEV := docker compose -f docker-compose.dev.yml

.DEFAULT_GOAL := help
.PHONY: help env up down dev dev-down build logs ps migrate seed shell-db lock \
        test test-backend test-frontend lint lint-backend lint-frontend clean

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example if missing
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")

up: env ## Build and start the production-like stack (frontend :3000, api :8000)
	$(COMPOSE) up -d --build

down: ## Stop the production-like stack
	$(COMPOSE) down

dev: env ## Start the dev stack with hot reload (frontend :5173, api :8000, db :5432)
	$(COMPOSE_DEV) up --build

dev-down: ## Stop the dev stack
	$(COMPOSE_DEV) down

build: ## Build images
	$(COMPOSE) build

logs: ## Tail logs for all services
	$(COMPOSE) logs -f

ps: ## Show service status
	$(COMPOSE) ps

migrate: ## Run alembic migrations in the backend container
	$(COMPOSE) exec backend alembic upgrade head

seed: ## Load demo seed data
	$(COMPOSE) exec backend python -m app.scripts.seed

shell-db: ## Open psql in the db container
	$(COMPOSE) exec db psql -U feedbackhub -d feedbackhub

test: test-backend test-frontend ## Run all tests locally

test-backend: ## Run backend tests locally (needs Postgres on localhost:5432)
	cd backend && pytest --cov=app --cov-report=term-missing --cov-fail-under=80

test-frontend: ## Run frontend tests locally
	cd frontend && npm test -- --run

lint: lint-backend lint-frontend ## Lint + type-check backend and frontend

lint-backend:
	cd backend && ruff check . && mypy app --ignore-missing-imports

lint-frontend:
	cd frontend && npm run lint && npm run type-check

clean: ## Stop stacks and remove volumes (DELETES DATA)
	$(COMPOSE) down -v
	$(COMPOSE_DEV) down -v

lock: ## Regenerate backend/requirements.lock from backend/requirements.txt (clean venv)
	rm -rf /tmp/fh-lockvenv && python3 -m venv /tmp/fh-lockvenv
	/tmp/fh-lockvenv/bin/pip install -q -r backend/requirements.txt
	{ echo "# Pinned runtime dependencies for the Docker image."; \
	  echo "# Generated from requirements.txt in a clean Python 3.12 venv (make lock). Do not edit by hand."; \
	  /tmp/fh-lockvenv/bin/pip freeze | grep -v "^pip==\|^setuptools=="; } > backend/requirements.lock
	rm -rf /tmp/fh-lockvenv
