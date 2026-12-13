# Architecture & Design Documentation

## 1. System Overview

Resolvr separates **Agentic Reasoning**, **Authorised Tool Execution**, **Persistent Workflow State**, and **Target Application Sandboxing** into cleanly decoupled layers:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    React + Vite Control Plane UI                        │
│  Cases & AI Brain | PRDs & Conflicts | PRs & Tickets | KB | Obs & Evals │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ REST + X-User-Id (RBAC)
┌───────────────────────────────▼─────────────────────────────────────────┐
│                       FastAPI Application Layer                         │
│   /api/cases  |  /api/prds  |  /api/prs  |  /api/knowledge  |  /evals   │
├─────────────────────────────────────────────────────────────────────────┤
│                     RBAC & Governance Guardrails                        │
│     ops_user  |  product_manager  |  engineer  |  admin                 │
├─────────────────────────────────────────────────────────────────────────┤
│                  Orchestration & Domain Engines                         │
│  • AgentOrchestrator (bounded ReAct loop + belief state + fallback)     │
│  • PRD Engine (versioning, conflict detection, HITL approval, tickets)  │
│  • Lifecycle Engine (PR merge, post-delivery validation, reopen)        │
├──────────────────┬──────────────────────────────────────────────────────┤
│   LLM Providers  │           Authorised Tool Registry                   │
│  • Gemini        │  • Sandbox Read: inspect_logs, query_sandbox_db,     │
│  • OpenAI        │    search_code, read_code, inspect_config, reproduce │
│  • Simulated     │  • Sandbox Write (Isolated): propose_patch,          │
│    (zero-key)    │    rollback_patch, run_sandbox_tests, create_pr      │
│                  │  • Knowledge/Workflow: search_kb, check_duplicates,  │
│                  │    update_prd, flag_conflict, escalate_case          │
└────────┬─────────┴──────────────┬───────────────────────────────────────┘
         │                        │
         ▼                        ▼
┌─────────────────┐    ┌──────────────────────────────────────────────────┐
│  SQLite State   │    │       FinCollect Sandbox + Shadow Copies         │
│  data/resolvr.db│    │  sandbox_app/ (prod) vs data/sandboxes/<case_id> │
└─────────────────┘    └──────────────────────────────────────────────────┘
```

## 2. Core Design Principles

1. **Dynamic Reasoning Loop (No Hardcoded Questionnaire)**:
   `AgentOrchestrator.run_turn` executes up to `max_agent_steps` iterations. At each step, the active `LLMProvider` receives the case history, `belief_state`, `asked_questions`, active PRDs/PRs, and accumulated `tool_observations`, returning either tool calls or a structured final decision.
2. **Classification Revision with Audit Trail**:
   Every classification change (including an initial hypothesis before tool evidence, such as `pending -> bug -> config_or_ops` in Scenario 3) is recorded as a `ClassificationEvent` with confidence, rationale, and tool evidence.
3. **Production Safety via Shadow Sandboxing**:
   Bug-fixing tools (`propose_patch`, `run_sandbox_tests`, `rollback_patch`) operate exclusively on an isolated copy in `data/sandboxes/<case_id>/sandbox_app/`. Production `sandbox_app/` is modified **only** when an authorised `engineer` or `admin` invokes `POST /api/prs/{pr_id}/review` with `approve_and_merge`, and `create_pr` explicitly blocks PR creation if `test_passed` is `False`.
4. **Non-Destructive PRD Evolution & Conflict Blocking**:
   PRDs are stored as immutable `PRDVersion` rows under a `PRDDocument`. Contradictory stakeholder inputs create a `ConflictRecord`, set `PRDDocument.status = 'conflict_blocked'`, and leave the prior agreed version intact. Approval (`POST /api/prds/{prd_id}/approve`) returns `409 Conflict` until resolved.
5. **Observability, Latency, Cost, and Graceful Degradation**:
   Every LLM step and tool call writes an `AuditLog` record containing actor, role, inputs/outputs, status (`success`, `error`, `denied`), latency (ms), tokens, and estimated USD cost. If a live LLM call fails (timeout/auth/quota), `AgentOrchestrator` logs `llm_fallback` and falls back to `SimulatedReasoningProvider`.
