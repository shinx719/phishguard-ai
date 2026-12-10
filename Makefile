# PhishGuard AI — common commands (GNU make; on Windows use Git Bash or run the commands directly)
.PHONY: install data train model api ui test lint build docker-up docker-down

install:        ## Python + frontend dependencies
	uv sync
	cd frontend && npm ci

data:           ## download raw corpora and build data/processed/dataset.csv
	uv run python scripts/download_data.py
	uv run python scripts/prepare_data.py

train:          ## full experiment: ablation, CV, model selection, calibration (~30 min)
	uv run python scripts/train.py

model:          ## download the released model instead of training
	uv run python scripts/download_model.py

api:            ## backend on http://127.0.0.1:8000 (Swagger UI: /docs)
	uv run python -m uvicorn app.main:app --app-dir backend --reload

ui:             ## frontend on http://localhost:5173
	cd frontend && npm run dev

test:
	uv run pytest -q
	cd frontend && npm run test

lint:
	uv run ruff check .
	uv run ruff format --check .
	cd frontend && npm run lint && npm run typecheck

build:
	cd frontend && npm run build

docker-up:      ## http://localhost:8080
	docker compose up -d --build

docker-down:
	docker compose down
