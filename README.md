# Procurement AI Agent

An AI-powered vendor comparison tool that automates procurement research, scoring, and report generation. Built with a LangGraph agent backend and a React wizard frontend, it guides users through a 5-phase workflow — from defining requirements to downloading a professional PowerPoint comparison deck.

## Table of Contents

- [Features](#features)
- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Environment Variables](#environment-variables)
  - [Running Locally](#running-locally)
  - [Running with Docker](#running-with-docker)
- [5-Phase Wizard Flow](#5-phase-wizard-flow)
- [API Reference](#api-reference)
- [Frontend Architecture](#frontend-architecture)
- [Backend Architecture](#backend-architecture)
  - [LangGraph Agent](#langgraph-agent)
  - [Dual-LLM Pattern](#dual-llm-pattern)
  - [RAG Pipeline](#rag-pipeline)
  - [Web Scraping](#web-scraping)
  - [Scoring Engine](#scoring-engine)
  - [Chart Generation](#chart-generation)
  - [PowerPoint Generation](#powerpoint-generation)
- [Data Models](#data-models)
- [Testing](#testing)
- [Configuration](#configuration)
- [License](#license)

---

## Features

- **Conversational intake** — Define comparison requirements through a structured form (category, use case, priorities, vendors, budget, etc.)
- **Automated web scraping** — Multi-strategy scraping with Jina Reader API (primary) and Crawl4AI browser fallback, plus DuckDuckGo search to gather vendor specs, pricing, reviews, and pros/cons
- **RAG knowledge base** — ChromaDB vector store with HuggingFace embeddings; auto-indexes scraped content for future queries
- **AI-powered scoring** — LLM-estimated scores with justifications across configurable weighted criteria; users can adjust weights and re-score in real-time
- **7 chart types** — Overall comparison bar, radar/spider, criteria breakdown, price comparison, weight distribution pie, value-for-money scatter, and gap analysis
- **PowerPoint export** — Professionally themed multi-slide deck with cover, executive summary, criteria table, vendor profiles, scoring matrix, recommendation, and appendix
- **Real-time streaming** — Server-Sent Events (SSE) with progressive vendor and scoring updates
- **Multi-provider LLM support** — Ollama (local), OpenRouter, and OpenAI
- **Phase navigation** — Users can freely navigate back and forth between phases, with state preserved via LangGraph checkpointing

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                        Frontend (React 19)                    │
│  ┌────────────┐  ┌──────────────────┐  ┌──────────────────┐  │
│  │ IntakeForm │  │ WizardContainer  │  │  PhaseIndicator  │  │
│  │ (Phase 1)  │  │ (Phases 2-5)     │  │  (Sidebar nav)   │  │
│  └──────┬─────┘  └────────┬─────────┘  └──────────────────┘  │
│         │                 │                                    │
│         │    SSE Stream   │   REST (intake, export, charts)   │
└─────────┼─────────────────┼──────────────────────────────────┘
          │                 │
          ▼                 ▼
┌──────────────────────────────────────────────────────────────┐
│                    Backend (FastAPI)                           │
│  ┌──────────────────────────────────────────────────────┐    │
│  │              LangGraph StateGraph                     │    │
│  │  ┌────────┐ ┌─────────────┐ ┌────────┐ ┌────────┐   │    │
│  │  │ Define │→│Intelligence │→│Scoring │→│ Review │   │    │
│  │  │  Node  │ │    Node     │ │  Node  │ │  Node  │   │    │
│  │  └────────┘ └─────────────┘ └────────┘ └───┬────┘   │    │
│  │                                            │         │    │
│  │                                    ┌───────▼──────┐  │    │
│  │                                    │  Generation  │  │    │
│  │                                    │     Node     │  │    │
│  │                                    └──────────────┘  │    │
│  └──────────────────────────────────────────────────────┘    │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                     Services                            │  │
│  │  ┌─────┐ ┌─────┐ ┌──────────┐ ┌───────┐ ┌──────────┐ │  │
│  │  │ LLM │ │ RAG │ │ Scraper  │ │Charts │ │   PPTX   │ │  │
│  │  └──┬──┘ └──┬──┘ └────┬─────┘ └───┬───┘ └────┬─────┘ │  │
│  │     │       │         │            │           │        │  │
│  │  Ollama/ ChromaDB  Jina Reader Matplotlib  python-pptx │  │
│  │  OpenAI/  + HF     + Crawl4AI  (7 types)  (themed)    │  │
│  │  OpenRouter Embed  + DDG                               │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

### Backend

| Component | Technology | Version |
|-----------|-----------|---------|
| Framework | FastAPI | >= 0.115 |
| Agent Orchestration | LangGraph (StateGraph) | >= 0.2 |
| LLM Integration | LangChain + LangChain-OpenAI + LangChain-Ollama | >= 0.3 |
| Vector Database | ChromaDB | >= 0.5 |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) | >= 3.0 |
| Web Scraping | Jina Reader API (primary) + Crawl4AI (fallback) + DuckDuckGo Search | >= 0.8 |
| Charts | Matplotlib | >= 3.8 |
| Reports | python-pptx | >= 1.0 |
| Streaming | SSE-Starlette | >= 2.0 |
| Python | 3.11+ | |

### Frontend

| Component | Technology | Version |
|-----------|-----------|---------|
| Framework | React | 19 |
| Language | TypeScript | ~5.9 |
| Build Tool | Vite | 8 |
| Styling | Tailwind CSS | v4 |
| Markdown | react-markdown + remark-gfm | |

### Infrastructure

| Component | Technology |
|-----------|-----------|
| Backend Container | Python 3.11-slim + Chromium (for Crawl4AI fallback) |
| Frontend Container | Node 24 (build) → Nginx Alpine (serve) |
| Orchestration | Docker Compose |

---

## Project Structure

```
Procurement-AI-Agent/
├── backend/
│   ├── app/
│   │   ├── agent/                  # LangGraph agent
│   │   │   ├── graph.py            # StateGraph definition & compilation
│   │   │   ├── state.py            # AgentState TypedDict
│   │   │   ├── prompts.py          # System prompts for each phase
│   │   │   └── nodes/              # Phase node implementations
│   │   │       ├── define.py       # Phase 1: Collect comparison context
│   │   │       ├── intelligence.py # Phase 2: RAG + scraping
│   │   │       ├── scoring.py      # Phase 3: Weighted scoring
│   │   │       ├── review.py       # Phase 4: Approval detection
│   │   │       └── generation.py   # Phase 5: PPTX generation
│   │   ├── models/                 # Pydantic data models
│   │   │   ├── chat.py             # ChatRequest validation
│   │   │   ├── comparison.py       # ComparisonContext
│   │   │   ├── vendor.py           # VendorProfile
│   │   │   ├── scoring.py          # ScoringCriterion, VendorScore, ScoringResult
│   │   │   └── report.py           # ComparisonReport
│   │   ├── routes/                 # FastAPI routers
│   │   │   ├── chat.py             # POST /api/chat/stream, /api/chat/override-phase
│   │   │   ├── intake.py           # POST /api/intake
│   │   │   ├── export.py           # GET /api/comparisons/{id}/export/pptx
│   │   │   └── charts.py           # GET /api/charts/{id}/{chart_name}
│   │   ├── services/               # Business logic services
│   │   │   ├── llm.py              # Multi-provider LLM factory
│   │   │   ├── rag.py              # ChromaDB search, ingest, search_or_scrape
│   │   │   ├── web_scraper.py      # Jina Reader + Crawl4AI + LLM extraction
│   │   │   ├── scoring_engine.py   # Weighted score calculation & ranking
│   │   │   ├── chart_generator.py  # 7 Matplotlib chart types
│   │   │   └── pptx_generator.py   # PowerPoint report builder
│   │   ├── config.py               # Pydantic settings (env vars)
│   │   └── main.py                 # FastAPI app entrypoint
│   ├── scripts/
│   │   └── ingest_knowledge.py     # Pre-load knowledge base from .md files
│   ├── tests/
│   │   ├── test_chart_generator.py
│   │   ├── test_pptx_generator.py
│   │   ├── test_rag.py
│   │   ├── test_scoring_engine.py
│   │   └── test_web_scraper.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   └── client.ts           # API client (SSE stream, REST calls)
│   │   ├── components/
│   │   │   ├── chat/
│   │   │   │   └── InputBar.tsx     # Chat input with quick-action chips
│   │   │   ├── layout/
│   │   │   │   └── PhaseIndicator.tsx  # Sidebar phase navigation
│   │   │   ├── phases/
│   │   │   │   ├── IntakeForm.tsx    # Phase 1 structured form
│   │   │   │   ├── VendorCard.tsx    # Vendor profile display
│   │   │   │   ├── ScoreTable.tsx    # Scoring matrix table
│   │   │   │   ├── ReviewPanel.tsx   # Review/approval panel
│   │   │   │   └── ExportButton.tsx  # PPTX download button
│   │   │   ├── shared/
│   │   │   │   ├── RichMarkdown.tsx  # Markdown renderer
│   │   │   │   └── ProgressLog.tsx  # Streaming progress log
│   │   │   └── wizard/
│   │   │       └── WizardContainer.tsx  # Main wizard orchestrator
│   │   ├── config/
│   │   │   └── PhaseConfig.ts       # Phase metadata & UI config
│   │   ├── hooks/
│   │   │   └── useChat.ts           # Core state management hook
│   │   ├── types/
│   │   │   └── index.ts             # TypeScript type definitions
│   │   ├── App.tsx                  # Root component
│   │   └── main.tsx                 # React entrypoint
│   ├── Dockerfile
│   ├── nginx.conf                   # Production proxy config
│   ├── index.html
│   └── package.json
├── docker-compose.yml
├── Makefile
├── .env.example
├── .gitignore
└── .dockerignore
```

---

## Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** (24 recommended)
- **An LLM provider** — one of:
  - [Ollama](https://ollama.com) (local, free)
  - [OpenRouter](https://openrouter.ai) API key
  - [OpenAI](https://platform.openai.com) API key

### Installation

```bash
# Clone the repository
git clone https://github.com/<your-org>/Procurement-AI-Agent.git
cd Procurement-AI-Agent

# Install all dependencies (backend venv + frontend npm)
make setup
```

This runs:
1. Creates a Python 3.11 virtual environment at `backend/venv/`
2. Installs all Python packages from `backend/requirements.txt`
3. Runs `crawl4ai-setup` to install the Chromium browser for web scraping
4. Runs `npm install` in `frontend/`
5. Copies `.env.example` to `.env` if it doesn't exist

### Environment Variables

Copy `.env.example` to `.env` and configure your LLM provider:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `openrouter` | LLM backend: `ollama`, `openrouter`, or `openai` |
| `OPENROUTER_API_KEY` | — | API key for OpenRouter |
| `OPENROUTER_MODEL` | `openai/gpt-4o` | Model name on OpenRouter |
| `OPENAI_API_KEY` | — | API key for OpenAI |
| `OPENAI_MODEL` | `gpt-4o` | OpenAI model name |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.1` | Ollama model name |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformers model for embeddings |
| `BACKEND_PORT` | `8000` | Backend server port |
| `FRONTEND_URL` | `http://localhost:5173` | Frontend origin for CORS |
| `CHROMA_PERSIST_DIR` | `./chroma_data` | ChromaDB persistence directory |

### Running Locally

```bash
# Start both backend and frontend in parallel
make dev
```

This starts:
- **Backend** at `http://localhost:8000` (FastAPI + Uvicorn with hot reload)
- **Frontend** at `http://localhost:5173` (Vite dev server)

You can also start them individually:

```bash
make backend    # Backend only
make frontend   # Frontend only
```

### Running with Docker

```bash
# Build and start all services
make docker

# Stop services
make docker-down
```

Docker Compose runs:
- **Backend** on port `8000` with persistent ChromaDB and output volumes
- **Frontend** on port `3000` via Nginx, proxying `/api/` to the backend
- Health checks on the backend before the frontend starts

---

## 5-Phase Wizard Flow

### Phase 1: Define Comparison

The user fills out a structured intake form with:

| Field | Required | Description |
|-------|----------|-------------|
| Category | Yes | Product/service type (e.g., "Laptops", "Cloud Providers") |
| Use Case | Yes | How it will be used (e.g., "Field service fleet of 200 units") |
| Priorities | Yes | What matters most (e.g., durability, cost, battery life) |
| Comparison Title | No | Human-readable title for the report |
| Budget Range | No | Budget constraint (e.g., "$500-$2000 per unit") |
| Vendor Names | No | Specific vendors to compare |
| Team Size | No | Number of users/units |
| Timeline | No | Decision timeline |
| Environment | No | Operating conditions |
| Current Solution | No | What's being replaced |
| Decision Criteria | No | How the decision will be made |

On submission, the context is validated and the agent advances to Phase 2.

### Phase 2: Gather Intelligence

The agent automatically:
1. Probes vendor domain homepages and searches DuckDuckGo with multiple strategies per vendor (specs, pricing, reviews, priority-specific)
2. Fetches page content via Jina Reader API (returns clean markdown), falling back to Crawl4AI headless Chromium for JavaScript-heavy pages
3. Uses an extraction LLM to parse structured vendor profiles (specs, pricing, pros/cons, reviews) from the scraped markdown
4. Retries extraction with relaxed prompts if the first pass yields incomplete data
5. Indexes all gathered content into ChromaDB for RAG queries
6. Stores structured vendor profiles as RAG documents for future lookups
7. Computes a confidence score (0-100%) per vendor based on data completeness
8. Auto-rescrapes vendors below 50% confidence

Progressive `vendor_update` SSE events let the frontend display profiles as they're gathered.

### Phase 3: Score & Compare

1. The agent generates 5-7 weighted scoring criteria based on the category, use case, and user priorities
2. An extraction LLM scores each vendor (1-10) on each criterion with one-sentence justifications citing specific evidence
3. The scoring engine computes weighted totals, ranks vendors, and identifies strengths/weaknesses
4. Users can adjust weights interactively (e.g., "increase cost weight to 40%") — the system re-normalizes and re-scores automatically

### Phase 4: Review Analysis

The agent presents a full comparison overview with rankings, recommendation, and key trade-offs. The user can:
- Approve the comparison to proceed to export
- Request modifications to criteria, weights, or vendors
- Ask follow-up questions about the analysis

Approval is detected via LLM classification of the user's message.

### Phase 5: Export Report

A PowerPoint (.pptx) report is generated containing:
1. **Cover slide** — Title, category, date
2. **Executive summary** — Winner, key findings, overall scores
3. **Evaluation criteria** — Criteria table with weights and descriptions
4. **Vendor profiles** — One slide per vendor with specs, pros/cons, price, reviews
5. **Scoring matrix** — Full criteria x vendor table with color-coded scores
6. **Charts** — Overall comparison, radar, breakdown, and value-for-money charts embedded
7. **Recommendation** — Winner rationale and strengths
8. **Appendix** — Assumptions, data sources, methodology

---

## API Reference

### Chat

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/chat/stream` | Send a message and receive SSE stream |
| `POST` | `/api/chat/override-phase` | Navigate to a specific phase |

**POST /api/chat/stream**

```json
{
  "session_id": "uuid-string",
  "message": "Compare Dell and Lenovo laptops"
}
```

Returns an SSE stream with events:
- `{"type": "token", "content": "..."}` — Streamed LLM response tokens
- `{"type": "state_update", "phase": "...", "vendors": [...], ...}` — State updates
- `{"type": "done"}` — Stream complete
- `{"type": "error", "content": "..."}` — Error

**POST /api/chat/override-phase**

```json
{
  "session_id": "uuid-string",
  "target_phase": "scoring",
  "comparison_approved": false
}
```

### Intake

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/intake` | Submit structured comparison context |

### Export

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/comparisons/{session_id}/export/pptx` | Download generated PowerPoint report |

### Charts

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/charts/{session_id}/{chart_name}` | Generate and return chart as PNG |

Available chart names: `overall`, `radar`, `breakdown`, `price`, `weight_pie`, `value`, `gap`

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check (returns LLM provider) |

---

## Frontend Architecture

The frontend is a single-page React application with a sidebar + main content layout.

### State Management

The `useChat` hook (`src/hooks/useChat.ts`) manages all application state:
- **Messages** — Chat history (user + assistant messages)
- **ComparisonState** — Current phase, vendors, scoring results, criteria, approval status
- **Streaming** — SSE connection state

Key design decisions:
- **Phase gating** — The frontend controls phase transitions via explicit button clicks; SSE `state_update` events update data but do not change the displayed phase
- **Progressive updates** — Vendor profiles and scoring results stream in real-time via custom SSE events
- **Auto-triggers** — After intake submission, the hook automatically sends a message to start intelligence gathering

### Component Structure

- **`App.tsx`** — Root layout with sidebar and main content area
- **`IntakeForm`** — Phase 1 structured form (shown instead of the wizard)
- **`WizardContainer`** — Phases 2-5 with chat, phase-specific panels, and action buttons
- **`PhaseIndicator`** — Sidebar navigation showing progress through all 5 phases
- **`VendorCard`** — Displays vendor profiles with specs, price, pros/cons, confidence badge
- **`ScoreTable`** — Interactive scoring matrix with criteria weights
- **`ReviewPanel`** — Comparison summary with approve/modify actions
- **`ExportButton`** — Download button for the generated PPTX
- **`InputBar`** — Chat input with phase-specific quick-action chips
- **`ProgressLog`** — Streaming progress log for long-running operations
- **`RichMarkdown`** — Markdown renderer with GFM support

---

## Backend Architecture

### LangGraph Agent

The agent is implemented as a LangGraph `StateGraph` with 5 phase nodes. Each node:
1. Receives the full `AgentState` (messages, context, vendors, scores, etc.)
2. Performs phase-specific logic (extraction, scraping, scoring)
3. Returns a partial state update that LangGraph merges into the graph state

The graph uses `MemorySaver` for session-based checkpointing, allowing state to persist across requests and enabling backward/forward phase navigation.

```python
AgentState(TypedDict):
    messages: list[BaseMessage]     # Conversation history (append-only)
    session_id: str
    current_phase: Literal[...]     # define | intelligence | scoring | review | generation | complete
    comparison_context: ComparisonContext  # Phase 1 output
    vendors: list[VendorProfile]          # Phase 2 output
    scoring_result: ScoringResult         # Phase 3 output
    criteria: list[ScoringCriterion]      # Phase 3 output
    comparison_approved: bool             # Phase 4 output
    pptx_path: str                        # Phase 5 output
```

### Dual-LLM Pattern

Each phase uses two LLM instances:

| LLM | Temperature | Streaming | Purpose |
|-----|------------|-----------|---------|
| **Extraction LLM** | 0 | No | JSON extraction, scoring, classification (tagged `["extraction"]` to filter from SSE) |
| **Conversational LLM** | 0.3 | Yes | User-facing responses streamed via SSE |

Both share the same provider/model. The extraction tag prevents internal JSON outputs from appearing in the chat stream.

### RAG Pipeline

- **Vector store**: ChromaDB with `vendor_knowledge` collection
- **Embeddings**: HuggingFace `all-MiniLM-L6-v2` (local, no API needed)
- **Chunking**: `RecursiveCharacterTextSplitter` with 500-char chunks, 50-char overlap
- **search_or_scrape pattern**: Query ChromaDB first → if results don't mention the target vendor → scrape the web → ingest into ChromaDB → re-query

### Web Scraping

LLM-first scraping pipeline: domain probe + DDG search → Jina Reader (primary) + Crawl4AI (fallback) → markdown cleaning → LLM structured extraction with retry.

1. **Probe**: Check vendor's own domain homepage for product information
2. **Search**: DuckDuckGo queries for specs, pricing, reviews, and user priorities per vendor
3. **Fetch**: Jina Reader API converts pages to clean markdown (primary); Crawl4AI headless Chromium as fallback for JavaScript-heavy pages
4. **Extract**: LLM-based structured extraction parses vendor profiles (specs, pricing, pros/cons, reviews) from markdown content, with retry on incomplete results
5. **Security**: Prompt injection patterns stripped, text length capped

URL filtering blocks non-English domains, social media, and forum sites. Preferred tech review domains are prioritized.

### Scoring Engine

The `calculate_scores` function in `scoring_engine.py`:
1. Normalizes criteria weights to sum to 1.0
2. Computes weighted totals per vendor: `sum(score * weight)` for each criterion
3. Ranks vendors by weighted total (descending)
4. Identifies strengths (scores >= 7) and weaknesses (scores <= 4)
5. Generates a summary with winner and price range

### Chart Generation

Seven Matplotlib chart types with a consistent branded theme:

| Chart | Type | Description |
|-------|------|-------------|
| `overall` | Horizontal bar | Total weighted scores per vendor |
| `radar` | Spider/radar | Scores per criterion per vendor (overlay) |
| `breakdown` | Grouped vertical bar | Score by criterion per vendor |
| `price` | Horizontal bar | Price comparison (vendors with known prices) |
| `weight_pie` | Donut chart | Criteria weight distribution |
| `value` | Scatter plot | Price vs. weighted score with "best value" zone |
| `gap` | Grouped bar + threshold | Performance vs. target (7.0) threshold line |

Charts use a consistent color palette (`#2563EB`, `#059669`, `#D97706`, etc.) and are rendered at 200 DPI.

### PowerPoint Generation

The `pptx_generator.py` service creates a themed multi-slide deck using python-pptx with:
- Custom color palette (Slate/Blue/Emerald/Amber/Red)
- Modular typography scale
- Embedded Matplotlib charts
- Color-coded score cells (green >= 7, amber >= 5, red < 5)
- Branded slide headers and footer bars

---

## Data Models

### ComparisonContext

Captures the user's comparison requirements. Required fields: `category`, `use_case`, `priorities`.

### VendorProfile

Represents a single vendor with:
- Identity: `id`, `name`, `vendor`, `category`
- Data: `price`, `specs` (key-value), `pros`, `cons`, `review_summary`
- Metadata: `source` (user/scraped/rag), `source_url`, `confidence_score` (0-1), `sources_count`, `raw_intel`

### ScoringCriterion

A scoring dimension with `name`, `weight` (0-1, all sum to 1.0), and `description`.

### VendorScore

Per-vendor scoring result with `criterion_scores` (name → 1-10), `criterion_justifications`, `weighted_total`, `rank`, `strengths`, and `weaknesses`.

### ScoringResult

Complete scoring output: `criteria`, `vendor_scores` (ranked), `winner_id`, `winner_name`, `summary`, and `assumptions`.

---

## Testing

```bash
# Run all backend tests
make test

# Run specific test files
cd backend && source venv/bin/activate
python -m pytest tests/test_scoring_engine.py -v
python -m pytest tests/test_chart_generator.py -v
python -m pytest tests/test_pptx_generator.py -v
python -m pytest tests/test_web_scraper.py -v
python -m pytest tests/test_rag.py -v
```

Test coverage:
- **Scoring engine** — Weighted calculation, ranking, normalization, edge cases
- **Chart generator** — All 7 chart types render without errors
- **PPTX generator** — Report generation with various vendor/scoring configurations
- **Web scraper** — URL filtering, sanitization, scraping pipeline
- **RAG** — Ingest, search, freshness, vendor profile extraction

---

## Configuration

### Scraper Settings

| Setting | Default | Description |
|---------|---------|-------------|
| `SCRAPER_TIMEOUT` | `15` | HTTP request timeout (seconds) |
| `SCRAPER_MAX_PAGES` | `5` | Max pages to scrape per vendor |
| `SCRAPER_RATE_LIMIT` | `1.0` | Seconds between DuckDuckGo searches |
| `SCRAPER_BROWSER_HEADLESS` | `true` | Run Crawl4AI browser in headless mode |
| `SCRAPER_PAGE_TIMEOUT` | `30000` | Browser page timeout (ms) |

### Pre-loading Knowledge

To seed the RAG knowledge base with custom documents:

```bash
# Place .md files in backend/app/data/knowledge/
mkdir -p backend/app/data/knowledge
cp my-vendor-data.md backend/app/data/knowledge/

# Run the ingestion script
cd backend && source venv/bin/activate
python -m scripts.ingest_knowledge
```

If no knowledge directory exists, the agent builds its knowledge base entirely through web scraping during Phase 2.

### Cleanup

```bash
# Remove all generated files and dependencies
make clean
```

This removes `__pycache__`, `chroma_data`, `output`, `node_modules`, and `dist`.

---

## License

This project is provided as-is. See the repository for license details.
