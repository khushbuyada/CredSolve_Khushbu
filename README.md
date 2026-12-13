# CredSolve_Khushbu — Resolvr Autonomous AI Product & Engineering Agent

> **Live Deployment (AWS EC2)**
>
> | Endpoint | URL |
> |---|---|
> | **Live Application UI** | **http://32.237.78.124/** |
> | **Named Public Alias (`nip.io`)** | http://credresolve.32.237.78.124.nip.io/ |
> | **API Health Check** | http://32.237.78.124/api/health |
> | **Interactive API Docs (Swagger)** | http://32.237.78.124/docs |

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

Every file in the repository and its responsibility:

```text
CredSolve_Khushbu/
├── .env.example                          # Template for LLM provider mode, API keys, and model selection
├── .gitignore                            # Excludes Python caches, runtime SQLite DBs, .env, node_modules, and dist
├── Dockerfile                            # Multi-stage container build (Node frontend build + Python FastAPI runtime)
├── docker-compose.yml                    # Single-command service definition exposing port 8000 and persisting ./data
├── requirements.txt                      # Python dependencies (FastAPI, Uvicorn, SQLAlchemy, Pydantic, OpenAI, Gemini, Pytest)
├── README.md                             # Project overview, setup instructions, test commands, and file guide
│
├── backend/                              # Core FastAPI Platform, Agent Orchestrator, Tools, and Persistence
│   ├── __init__.py                       # Package marker for backend module
│   ├── main.py                           # FastAPI app entrypoint, CORS, startup DB seeding, router wiring, static UI mount
│   ├── config.py                         # Pydantic settings for DB paths, LLM providers/models, shadow sandboxes, and step limits
│   ├── db.py                             # SQLAlchemy engine, SessionLocal factory, DeclarativeBase, and get_db dependency
│   ├── models.py                         # ORM tables: User, Case, Message, ClassificationEvent, PRDDocument, PRDVersion, ConflictRecord, Ticket, PullRequest, FollowUp, KnowledgeEntry, FeedbackRecord, AuditLog, EvalRun
│   ├── schemas.py                        # Pydantic request/response schemas for cases, PRDs, conflicts, PR reviews, feedback, and KB
│   ├── rbac.py                           # Role-Based Access Control matrix (ops_user, product_manager, engineer, admin) and header auth guard
│   ├── seed.py                           # Seeds initial 5 RBAC users and baseline Knowledge Base compliance/product/bug rules
│   │
│   ├── agent/                            # Autonomous Reasoning, PRD Governance, and Lifecycle Engines
│   │   ├── __init__.py                   # Package marker for agent modules
│   │   ├── orchestrator.py               # Bounded ReAct loop, context builder, classification revision logging, cost/latency accounting, and live-LLM fallback
│   │   ├── prd_engine.py                 # PRD stakeholder approval gate (409 conflict blocking), conflict resolution, and ticket generation
│   │   └── lifecycle.py                  # PR review & merge to sandbox, post-delivery validation/reopen tracking, and autonomous follow-ups
│   │
│   ├── api/                              # FastAPI REST Routers
│   │   ├── __init__.py                   # Package marker for API routers
│   │   ├── auth.py                       # GET /api/users and GET /api/me for RBAC personas and permissions
│   │   ├── cases.py                      # Case CRUD, multi-turn conversation turns, follow-up triggers/responses, and validation/reopen
│   │   ├── prds.py                       # List versioned PRDs, approve PRDs, and resolve stakeholder conflicts
│   │   ├── engineering.py                # List & review Pull Requests (approve/merge/reject) and manage engineering/escalation Tickets
│   │   ├── knowledge.py                  # Knowledge Base CRUD and human AI feedback/classification override submission
│   │   ├── observability.py              # Telemetry summary, audit logs, dynamic /api/scenarios, runtime /api/settings/llm, and sandbox explorer/simulator/reset
│   │   └── evals.py                      # List EvalRuns and trigger benchmark or custom unseen evaluation runs
│   │
│   ├── llm/                              # Multi-Provider LLM Abstraction
│   │   ├── __init__.py                   # Provider factory selecting OpenAI, Gemini, or SimulatedReasoningProvider based on config/keys
│   │   ├── base.py                       # Abstract LLMProvider interface, ToolCallRequest/LLMResponse dataclasses, and USD cost estimator
│   │   ├── openai_provider.py            # Live OpenAI / OpenAI-compatible function-calling adapter
│   │   ├── gemini_provider.py            # Live Google Gemini JSON-structured tool-calling adapter
│   │   └── simulated_provider.py         # Dynamic zero-key observation-driven agent (discovers schema/code/configs, computes evidence, detects PRD conflicts)
│   │
│   └── tools/                            # Authorised Tool Registry & Integrations
│       ├── __init__.py                   # build_tool_registry() wiring sandbox, knowledge, and workflow tools
│       ├── registry.py                   # ToolRegistry enforcing per-tool RBAC permissions, latency timing, and AuditLog persistence
│       ├── sandbox_tools.py              # Read-only DB/log/code/config inspection, endpoint reproduction, shadow patching, pytest runner, rollback, and PR creation
│       ├── knowledge_tools.py            # Lexical KB search, duplicate case detection, and continuous learning persistence
│       └── workflow_tools.py             # PRD versioning, stakeholder conflict flagging, ticket creation, engineering escalation, and follow-up requests
│
├── sandbox_app/                          # FinCollect — Target Application Sandbox for Bug Investigation & Testing
│   ├── __init__.py                       # Package marker for FinCollect sandbox
│   ├── db.py                             # Resettable operational SQLite DB (payments, agents, call_logs, whatsapp_queue)
│   ├── dashboard_service.py              # Daily collection summary service (contains intentional UTC boundary & REVERSED payment bug for Scenario 1)
│   ├── dialer_service.py                 # Outbound call gatekeeper enforcing quiet-hours policy from calling_policy.json (Scenario 3)
│   ├── whatsapp_service.py               # Reminder batch dispatcher with gateway rate limit & retry bug (Scenario 5)
│   ├── report_service.py                 # Collection report exporter (JSON-only with PII masking; CSV raises NotImplementedError for Scenario 4)
│   ├── config/
│   │   ├── calling_policy.json           # RBI/TRAI Fair Practices quiet hours config (19:00–08:00 IST, POL-CALLING-2026)
│   │   └── feature_flags.json            # Feature flags (mask_pii_in_exports, csv_export_enabled, ai_call_wrapup_copilot, whatsapp_rate_limit_per_batch)
│   ├── logs/
│   │   └── app.log                       # Structured operational logs across dashboard, dialer, WhatsApp, and report services
│   └── tests/
│       ├── test_dashboard.py             # Verifies IST calendar window and SETTLED-only filtering (fails on baseline until patched)
│       ├── test_dialer.py                # Verifies daytime calls allowed and post-7 PM calls blocked by compliance policy
│       ├── test_reports.py               # Verifies default phone number PII masking in JSON exports
│       └── test_whatsapp.py              # Regression guards for requeueable failed messages and batch backoff delivery
│
├── frontend/                             # React + Vite Control Plane UI
│   ├── index.html                        # HTML shell loading Inter & JetBrains Mono fonts and Vite entrypoint
│   ├── package.json                      # Frontend dependencies (react, react-dom, lucide-react, vite)
│   ├── package-lock.json                 # Locked npm dependency tree
│   ├── vite.config.js                    # Vite config with /api proxy to FastAPI on port 8000
│   └── src/
│       ├── main.jsx                      # React root mount
│       ├── api.js                        # Fetch wrapper injecting X-User-Id RBAC header and normalizing API errors
│       ├── styles.css                    # Dark glassmorphic theme, RoleSwitcher popover, diff viewer, markdown, and responsive layout
│       └── App.jsx                       # Full SPA: Cases & AI Brain Inspector, RoleSwitcher, MarkdownView, DiffViewer, PRDStructuredView, Conflicts, PRs & Tickets, KB, Observability, Runtime LLM Settings, Sandbox Simulator, and Evals
│
├── evals/                                # Automated AI Evaluation Framework
│   ├── __init__.py                       # Package marker for evals
│   ├── dataset.py                        # Golden test suite covering all 5 mandatory scenarios plus duplicate detection
│   ├── evaluator.py                      # Isolated DB evaluator scoring classification, status, invariants, RBAC, non-redundancy, latency, and cost
│   ├── run_evals.py                      # CLI runner (`python -m evals.run_evals`) printing JSON results
│   ├── latest_report.json                # Most recent machine-readable evaluation run output
│   └── latest_report.md                  # Most recent Markdown evaluation summary table
│
├── tests/                                # Platform End-to-End Test Suite
│   └── test_platform_e2e.py              # FastAPI TestClient suite covering Scenarios 1–5, RBAC 403/409 gates, validation/reopen, and dynamic endpoints
│
└── docs/                                 # Architecture, Decisions, Walkthroughs & Limitations
    ├── ARCHITECTURE.md                   # High-level system architecture diagram, core design principles, and safety boundaries
    ├── DECISION_LOG.md                   # Engineering decision log (approaches considered, chosen, trade-offs, and bug-driven refinements)
    ├── DEMO_GUIDE.md                     # Step-by-step walkthrough for demonstrating all 5 mandatory scenarios in the UI
    └── LIMITATIONS.md                    # Honest disclosure of current limitations, assumptions, and production hardening gaps
```
