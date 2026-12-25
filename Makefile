# Doc Assistant: common tasks. `make help` lists them.
.PHONY: help install setup doctor migrate dev api worker web eval reembed docker-up docker-down docker-logs

help:
	@echo "First time:   make install   then   make setup   then   make migrate"
	@echo ""
	@echo "  make install      Create the Python environment and install every package (+ the web app's)"
	@echo "  make setup        Choose your chat model and enter its API key (writes .env)"
	@echo "  make doctor       Check that the chosen models and keys really work"
	@echo "  make migrate      Create or update the database tables (the database must be running)"
	@echo "  make dev          Run API + worker + web app together (Ctrl+C stops all)"
	@echo "  make api|worker|web   Run one of them on its own"
	@echo "  make eval         Measure search quality on eval/questions.json"
	@echo "  make reembed      Re-embed stored documents (only after changing the embedding model in code)"
	@echo "  make docker-up    Build and start everything in Docker (needs .env from make setup)"
	@echo "  make docker-down  Stop the Docker stack (data is kept)"

install:
	@command -v uv >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/getting-started/installation/"; exit 1; }
	uv sync
	cd frontend && npm install
	@echo ""
	@echo "Installed. Next: make setup"

setup:
	@uv run python -m scripts.setup

doctor:
	@uv run python -m scripts.check_models

migrate:
	uv run python -m app.migration

api:
	uv run uvicorn app.main:app --reload

worker:
	uv run python -m app.worker

web:
	cd frontend && npm run dev

dev:
	@trap 'kill 0' INT TERM EXIT; \
	uv run uvicorn app.main:app --reload & \
	uv run python -m app.worker & \
	(cd frontend && npm run dev) & \
	wait

eval:
	uv run python -m scripts.eval_retrieval

reembed:
	uv run python -m scripts.reembed
	@echo "That was a dry run. To apply:  uv run python -m scripts.reembed --apply"

docker-up:
	@test -f .env || { echo "No .env yet: run  make setup  first"; exit 1; }
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f
