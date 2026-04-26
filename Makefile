.PHONY: help install dev test lint format migrate seed train run-api run-dashboard docker-up docker-down clean

help:
	@echo "Available commands:"
	@echo "  make install        - Install dependencies"
	@echo "  make dev            - Install dev dependencies"
	@echo "  make test           - Run tests"
	@echo "  make lint           - Run linter"
	@echo "  make format         - Format code"
	@echo "  make migrate        - Run database migrations"
	@echo "  make seed           - Seed database with sample data"
	@echo "  make train          - Train ML models"
	@echo "  make run-api        - Run FastAPI server"
	@echo "  make run-dashboard  - Run Streamlit dashboard"
	@echo "  make docker-up      - Start all containers"
	@echo "  make docker-down    - Stop all containers"
	@echo "  make setup          - Full setup (install, migrate, seed, train)"
	@echo "  make clean          - Clean temporary files"

install:
	pip install -r requirements.txt

dev:
	pip install -r requirements-dev.txt

test:
	pytest tests/ -v --cov=src

lint:
	ruff check src/
	black --check src/

format:
	black src/
	isort src/

migrate:
	alembic upgrade head

seed:
	python scripts/seed_data.py

train:
	python scripts/train_models.py

run-api:
	uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000

run-dashboard:
	streamlit run src/dashboard/app.py

docker-up:
	docker-compose -f docker-compose.yml up -d --build

docker-down:
	docker-compose -f docker-compose.yml down

setup: install migrate seed train
	@echo "Setup complete!"

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov
