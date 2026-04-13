.PHONY: dev backend frontend docker test clean

# Development
dev:
	@echo "Starting backend and frontend..."
	@make backend & make frontend

backend:
	cd backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

# Setup
setup-backend:
	cd backend && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt

setup-frontend:
	cd frontend && npm install

setup: setup-backend setup-frontend
	cp -n .env.example .env || true

# Docker
docker:
	docker compose up --build

docker-down:
	docker compose down

# Testing
test:
	cd backend && source venv/bin/activate && python -m pytest tests/ -v

# Clean
clean:
	rm -rf backend/__pycache__ backend/app/__pycache__
	rm -rf backend/chroma_data backend/output
	rm -rf frontend/node_modules frontend/dist
