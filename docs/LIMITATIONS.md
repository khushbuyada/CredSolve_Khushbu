# Known Limitations & Unresolved Problems

1. **Deterministic vs. Open-Ended Reasoning Without External API Keys**:
   When `OPENAI_API_KEY` and `GEMINI_API_KEY` are unset, `SimulatedReasoningProvider` runs an observation-driven state machine tailored to the FinCollect sandbox domains and general intake fallback. Unseen domains require a live LLM key (`GEMINI_API_KEY` or `OPENAI_API_KEY`) for deep code reasoning across arbitrary files.
2. **Shadow Sandbox Isolation**:
   Candidate patches run in `data/sandboxes/<case_id>/` via Python `subprocess` rather than isolated Docker/Firecracker containers. While path-traversal and SQL `SELECT`-only guards exist, untrusted LLM-generated patches in a multi-tenant production environment should run inside ephemeral containers with CPU/memory/network limits.
3. **Lexical Duplicate & Knowledge Retrieval**:
   `search_kb` and `check_duplicates` use token overlap and Jaccard similarity rather than dense vector embeddings. Paraphrased duplicates with disjoint vocabulary (e.g., *"dialer lags"* vs *"outbound call connection takes 15 seconds"*) may require an embedding index in production.
4. **Authentication Stub for Demo Ergonomics**:
   RBAC uses the `X-User-Id` header switcher to let reviewers test all 4 roles (`ops_user`, `product_manager`, `engineer`, `admin`) easily. Production deployment requires replacing `get_current_user` in `backend/rbac.py` with verified JWT/OIDC tokens.
5. **Synchronous Turn Execution & Follow-Up Polling**:
   Follow-ups are persisted in SQLite and triggered manually or via API (`POST /api/cases/{id}/followup`), rather than dispatched over background cron/Slack/email webhooks.
6. **Demonstration Video**:
   This repository includes full source code, automated evaluation reports, end-to-end tests, and a step-by-step [Demo Guide](DEMO_GUIDE.md), rather than a pre-recorded screen capture video file.
