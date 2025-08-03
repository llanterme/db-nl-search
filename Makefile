.PHONY: install test lint format run clean dev-install docker-build docker-run help

# Default target
help:
	@echo "Available commands:"
	@echo "  install     - Install production dependencies"
	@echo "  dev-install - Install development dependencies"
	@echo "  test        - Run test suite with coverage"
	@echo "  lint        - Run code quality checks"
	@echo "  format      - Auto-format code"
	@echo "  run         - Run the application"
	@echo "  docker-build - Build Docker image"
	@echo "  docker-run  - Run application in Docker"
	@echo "  clean       - Clean build artifacts"

install:
	uv sync --no-dev

dev-install:
	uv sync
	uv run pre-commit install

test:
	uv run pytest

lint:
	uv run ruff check src tests
	uv run mypy src

format:
	uv run black src tests
	uv run ruff check --fix src tests

run:
	uv run uvicorn db_nl_search.api.main:app --reload --host 0.0.0.0 --port 8000

docker-build:
	docker build -t db-nl-search .

docker-run:
	docker run -p 8000:8000 --env-file .env db-nl-search

clean:
	rm -rf dist/
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete