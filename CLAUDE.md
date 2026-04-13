# Procurement AI Agent

AI-powered vendor comparison tool for procurement decisions. Uses LangGraph StateGraph with a 5-phase wizard flow.

## Architecture
- **Backend**: Python/FastAPI + LangGraph + ChromaDB (RAG) + SSE streaming
- **Frontend**: React 19 + TypeScript + Vite + Tailwind CSS v4

## 5-Phase Flow
1. **Define Comparison** — Collect category, vendors, priorities, budget, context
2. **Gather Intelligence** — RAG + web scraping to build vendor profiles
3. **Score & Compare** — Configurable weighted scoring engine
4. **Review Analysis** — Side-by-side comparison review
5. **Export Report** — Generate PPTX comparison deck

## Key Patterns
- **Dual-LLM**: Extraction LLM (temp=0, no stream) + Conversational LLM (temp=0.3, streaming)
- **SSE Streaming**: Extraction tags filtered from client stream
- **Phase Gating**: Frontend controls phase transitions via buttons, not SSE
- **search_or_scrape**: RAG first, auto-scrape on miss, re-index, retry

## Commands
```bash
make setup          # Install all deps
make dev            # Start backend + frontend
make test           # Run backend tests
make docker         # Docker compose up
```

## Env Vars
Copy `.env.example` to `.env` and set your LLM API key.
