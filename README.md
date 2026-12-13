# CredSolve_Khushbu — Resolvr Autonomous AI Product & Engineering Agent

**Resolvr** is an AI-native Product & Engineering Operations platform that accepts ambiguous natural-language requests from business and operations teams, gathers missing context dynamically, classifies and revisits decisions with evidence, autonomously investigates and patches bugs in an isolated sandbox, synthesizes versioned PRDs with stakeholder conflict detection, enforces RBAC and human-in-the-loop gates, and tracks ownership through post-delivery validation.

---

## Quick Start

### 1. Prerequisites
- Python 3.12+
- Node.js 22+ (only needed if rebuilding frontend assets; prebuilt `frontend/dist` can be served directly by FastAPI)

### 2. Install Dependencies
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
```

### 3. Configure Environment (Optional LLM Keys)
```bash
cp .env.example .env
```
By default (`RESOLVR_LLM_PROVIDER=auto`), Resolvr uses **Google Gemini** or **OpenAI** when `GEMINI_API_KEY` or `OPENAI_API_KEY` is present in `.env`, and automatically runs with `SimulatedReasoningProvider` (a genuine multi-step tool-calling agent operating on the live FinCollect sandbox) when no external API key is configured.

### 4. Run the Platform
```bash
uvicorn backend.main:app --reload --port 8000
```
Open **http://127.0.0.1:8000** in your browser.
(For frontend hot-reload development, also run `cd frontend && npm run dev` on port `5173`, which proxies `/api` to `:8000`.)

### 5. Run Docker (Single-Command Deploy)
```bash
docker compose up --build
```

### 6. Run Tests & AI Evaluation Suite
```bash
# End-to-end platform tests (all 5 mandatory scenarios + RBAC + lifecycle)
python -m pytest tests/ -v

# AI evaluation suite (8 scored cases -> evals/latest_report.json & .md)
python -m evals.run_evals

# Baseline FinCollect sandbox tests (2 intentional baseline bugs fail until patched)
python -m pytest sandbox_app/tests -v
```

---

## Project Structure

- `backend/` — FastAPI app, SQLAlchemy models, RBAC, LLM providers, tool registry, ReAct orchestrator, PRD/conflict engine, lifecycle & follow-up engine.
- `sandbox_app/` — **FinCollect**, a realistic target collections application (Dashboard, Dialer, WhatsApp Dispatcher, Report Exporter, SQLite operational DB, logs, compliance configs, and pytest suite).
- `frontend/` — React + Vite Control Plane UI (Cases & Agent Brain, PRDs & Conflicts, PRs & Tickets, Knowledge & Feedback, Observability & Evals).
- `evals/` — Automated AI Evaluation Framework (`dataset.py`, `evaluator.py`, `run_evals.py`).
- `tests/` — End-to-end pytest suite (`test_platform_e2e.py`).
- `docs/` — [Architecture](docs/ARCHITECTURE.md), [Decision Log](docs/DECISION_LOG.md), [Demo Guide](docs/DEMO_GUIDE.md), and [Known Limitations](docs/LIMITATIONS.md).
