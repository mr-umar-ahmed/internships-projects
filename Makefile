.PHONY: setup lint format typecheck test test-cov docker-up docker-down train-vitalsense train-pricemind datasets-audit benchmarks demo

UV := py -3.12 -m uv
PYTHON := .venv/Scripts/python

setup:
	$(UV) sync --all-packages
	$(PYTHON) -m pre_commit install || true

lint:
	$(UV) run ruff check platform-core products bridge
	$(UV) run black --check platform-core products bridge

format:
	$(UV) run ruff check --fix platform-core products bridge
	$(UV) run black platform-core products bridge

typecheck:
	$(UV) run mypy platform-core products bridge

test:
	$(UV) run pytest

test-cov:
	$(UV) run pytest --cov=platform_core --cov=vitalsense --cov=pricemind --cov=lab_demand_pricing --cov-report=term-missing --cov-fail-under=80

datasets-audit:
	$(UV) run python -m vitalsense.data.audit
	$(UV) run python -m pricemind.data.download --mode synthetic

fetch-open-data:
	$(UV) run python scripts/fetch_open_data.py

bootstrap-models:
	$(UV) run python scripts/bootstrap_models.py

docker-up:
	docker compose -f infra/docker-compose.yml up -d

docker-down:
	docker compose -f infra/docker-compose.yml down

train-vitalsense:
	$(UV) run python -m vitalsense.models.train_baselines
	$(UV) run python -m vitalsense.models.train_deep

train-vitalsense-baselines:
	$(UV) run python -m vitalsense.models.train_baselines

train-vitalsense-deep:
	$(UV) run python -m vitalsense.models.train_deep

train-pricemind:
	$(UV) run python -m pricemind.models.train_baselines
	$(UV) run python -m pricemind.models.train_rl

train-pricemind-baselines:
	$(UV) run python -m pricemind.models.train_baselines

train-pricemind-rl:
	$(UV) run python -m pricemind.models.train_rl

benchmarks:
	$(UV) run python scripts/reproduce_results.py

demo:
	$(UV) run python scripts/run_demo.py
