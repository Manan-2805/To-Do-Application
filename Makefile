# Makefile — Developer shortcuts for TodoSphere

# ──────────────────────────────────────────
# Variables
# ──────────────────────────────────────────
APP        := todosphere
DC         := docker compose
BACKEND    := todosphere-dev-backend

# Performance testing defaults
users      ?= 50
rate       ?= 10
time       ?= 60s

.DEFAULT_GOAL := help

# ──────────────────────────────────────────
# Help — auto-generated from ## comments
# ──────────────────────────────────────────
.PHONY: help
help:  ## Show this help message
	@python -B -c "import sys, re; lines = [m.groups() for f in sys.argv[1:] for l in open(f, encoding='utf-8') if (m := re.match(r'^([a-zA-Z_-]+):.*?## (.*)$$', l))]; [print(f'  \x1b[36m{k:<22}\x1b[0m {v}') for k, v in sorted(lines)]" $(MAKEFILE_LIST)

# ──────────────────────────────────────────
# Development
# ──────────────────────────────────────────
.PHONY: build
build:  ## Build all dev images fresh (no cache)
	$(DC) build --no-cache

.PHONY: up
up:  ## Start the full dev stack in background
	$(DC) up -d

.PHONY: up-build
up-build:  ## Build and start the full dev stack
	$(DC) up -d --build

.PHONY: down
down:  ## Stop and remove containers (keep volumes)
	$(DC) down --remove-orphans

.PHONY: down-clean
down-clean:  ## Stop containers and remove volumes (DESTROYS DATA)
	$(DC) down -v --remove-orphans

.PHONY: restart
restart:  ## Restart all containers
	$(DC) restart

.PHONY: logs
logs:  ## Follow logs from all containers
	$(DC) logs -f

.PHONY: logs-backend
logs-backend:  ## Follow backend logs only
	$(DC) logs -f backend

.PHONY: logs-frontend
logs-frontend:  ## Follow frontend logs only
	$(DC) logs -f frontend

.PHONY: shell-backend
shell-backend:  ## Open a shell in the running backend container
	$(DC) exec backend bash

.PHONY: shell-frontend
shell-frontend:  ## Open a shell in the running frontend container
	$(DC) exec frontend sh

# ──────────────────────────────────────────
# Database
# ──────────────────────────────────────────
.PHONY: migrate
migrate:  ## Run alembic upgrade head
	$(DC) exec backend sh -c "alembic upgrade head"

.PHONY: migration
migration:  ## Create a new migration: make migration name="add table"
	$(DC) exec backend sh -c "alembic revision --autogenerate -m '$(name)'"

.PHONY: rollback
rollback:  ## Roll back the last migration
	$(DC) exec backend sh -c "alembic downgrade -1"

.PHONY: db-reset
db-reset:  ## Roll back all and re-migrate (DESTROYS DATA)
	$(DC) exec backend sh -c "alembic downgrade base && alembic upgrade head"

.PHONY: db-shell
db-shell:  ## Open a psql shell in the PostgreSQL container
	$(DC) exec db psql -U postgres -d todosphere

.PHONY: redis-shell
redis-shell:  ## Open a redis-cli shell
	$(DC) exec redis redis-cli

.PHONY: seed
seed:  ## Seed the dev database with demo data
	$(DC) exec backend python -B scripts/seed.py

# ──────────────────────────────────────────
# Testing, Code Quality & Security Scanning
# ──────────────────────────────────────────
.PHONY: check
check: ## Check code quality and dependency advisories
	cd backend && uv run --locked ruff check .
	cd backend && uv run --locked ruff format --check .
	cd backend && uv run --locked mypy src
	cd backend && uv run --locked bandit -c pyproject.toml -r src
	cd backend && uv run --locked pip-audit
	cd frontend && npm run lint
	cd frontend && npm run format:check
	cd frontend && npm run build
	cd frontend && npm audit --audit-level=high

.PHONY: check-fix
check-fix: ## Format backend and frontend files
	cd backend && uv run --locked ruff check --fix .
	cd backend && uv run --locked ruff format .
	cd frontend && npm run format

.PHONY: test
test: ## Run backend and frontend tests with isolated resources
	cd backend && uv run --locked python scripts/test_backend.py
	cd frontend && npm run test:coverage

.PHONY: test-perf
test-perf:  ## Run Locust performance tests (customizable: make test-perf users=100 rate=10 time=60s)
	$(DC) exec backend python -B -m locust \
		-f tests/performance/locustfile.py \
		--headless -u $(users) -r $(rate) --run-time $(time) \
		--only-summary \
		--html tests/performance/locust-report.html \
		--host http://localhost:8000

.PHONY: test-stress
test-stress: users = 500
test-stress: rate = 50
test-stress: time = 5m
test-stress:  ## Run Locust stress tests (customizable: make test-stress users=1000 rate=100 time=10m)
	$(DC) exec backend python -B -m locust \
		-f tests/performance/locustfile.py \
		--headless -u $(users) -r $(rate) --run-time $(time) \
		--only-summary \
		--html tests/performance/locust-report.html \
		--host http://localhost:8000

.PHONY: trivy-scan
trivy-scan:  ## Scan built Docker images for OS and package vulnerabilities using Trivy (ignores unfixable CVEs)
	@powershell -Command "$$failed = $$false; \
	$$ignoreFile = (Resolve-Path '.trivyignore').Path; \
	Write-Host '=== Running Trivy Security Scan (Backend Image) ===' -ForegroundColor Cyan; \
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v todosphere-trivy-cache:/root/.cache -v \"$${ignoreFile}:/root/.trivyignore:ro\" aquasec/trivy image --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed --ignorefile /root/.trivyignore to-do-application-backend:latest; \
	if ($$LASTEXITCODE -ne 0) { $$failed = $$true; Write-Host 'Backend Trivy scan found fixable HIGH/CRITICAL vulnerabilities!' -ForegroundColor Red } else { Write-Host 'Backend Trivy scan passed.' -ForegroundColor Green }; \
	Write-Host '=== Running Trivy Security Scan (Frontend Image) ===' -ForegroundColor Cyan; \
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v todosphere-trivy-cache:/root/.cache -v \"$${ignoreFile}:/root/.trivyignore:ro\" aquasec/trivy image --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed --ignorefile /root/.trivyignore to-do-application-frontend:latest; \
	if ($$LASTEXITCODE -ne 0) { $$failed = $$true; Write-Host 'Frontend Trivy scan found fixable HIGH/CRITICAL vulnerabilities!' -ForegroundColor Red } else { Write-Host 'Frontend Trivy scan passed.' -ForegroundColor Green }; \
	if ($$failed) { Write-Host '=== Trivy Scan FAILED ===' -ForegroundColor Red; exit 1 } else { Write-Host '=== Trivy Scan PASSED ===' -ForegroundColor Green }"

.PHONY: rebuild-backend
rebuild-backend:  ## Rebuild and restart backend container
	$(DC) build backend
	$(DC) up -d --force-recreate backend

.PHONY: rebuild-frontend
rebuild-frontend:  ## Rebuild and restart frontend container
	$(DC) build frontend
	$(DC) up -d --force-recreate frontend

# ──────────────────────────────────────────
# Production
# ──────────────────────────────────────────
.PHONY: prod-build
prod-build:  ## Build production images
	$(DC) -f docker-compose.prod.yml build

.PHONY: prod-up
prod-up:  ## Start the production stack
	$(DC) -f docker-compose.prod.yml up -d

.PHONY: prod-down
prod-down:  ## Stop the production stack
	$(DC) -f docker-compose.prod.yml down

# ──────────────────────────────────────────
# Cleanup
# ──────────────────────────────────────────
.PHONY: clean
clean:  ## Remove upload files and stop containers (keep images)
	$(DC) down --remove-orphans
	rm -rf backend/uploads/* 2>/dev/null || true
	rm -rf frontend/tests/test-results-logs/* 2>/dev/null || true

.PHONY: clean-all
clean-all:  ## Remove containers, volumes, images and build cache
	$(DC) down -v --remove-orphans
	docker image rm $(APP)-backend $(APP)-frontend 2>/dev/null || true
	docker builder prune -f
	rm -rf backend/uploads/* 2>/dev/null || true
	rm -rf frontend/tests/test-results-logs/* 2>/dev/null || true

# ──────────────────────────────────────────
# Infrastructure (LocalStack, Prometheus)
# ──────────────────────────────────────────
DC_INFRA := docker compose -f docker-compose.infra.yml

.PHONY: infra-up
infra-up:  ## Start infrastructure services (LocalStack, Prometheus) in background
	$(DC_INFRA) up -d

.PHONY: infra-down
infra-down:  ## Stop infrastructure services
	$(DC_INFRA) down

.PHONY: infra-logs
infra-logs:  ## Follow infrastructure service logs
	$(DC_INFRA) logs -f

.PHONY: infra-status
infra-status:  ## Show infrastructure container status
	$(DC_INFRA) ps

# ──────────────────────────────────────────
# KinD Cluster & Kubernetes
# ──────────────────────────────────────────
KIND_CLUSTER := todosphere

.PHONY: kind-create
kind-create:  ## Create the KinD cluster (one-time setup)
	kind create cluster --config k8s/kind-config.yml --name $(KIND_CLUSTER)

.PHONY: kind-delete
kind-delete:  ## Delete the KinD cluster
	kind delete cluster --name $(KIND_CLUSTER)

.PHONY: kind-status
kind-status:  ## Show KinD cluster info and pod status
	kubectl cluster-info --context kind-$(KIND_CLUSTER)
	kubectl get pods -n todosphere

.PHONY: k8s-apply
k8s-apply: ## Bootstrap infrastructure in the explicitly selected KinD context
	bash scripts/bootstrap-kind.sh kind-$(KIND_CLUSTER)

.PHONY: k8s-delete
k8s-delete:  ## Remove all application resources from KinD (keeps the cluster itself)
	kubectl delete namespace todosphere --ignore-not-found

