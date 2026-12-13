"""Dynamic ReAct Agent Orchestrator with classification revision, memory, and fallback."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from sqlalchemy.orm import Session

from backend.config import settings
from backend.llm import get_llm_provider
from backend.llm.simulated_provider import SimulatedReasoningProvider
from backend.models import (
    AuditLog,
    Case,
    ClassificationEvent,
    ConflictRecord,
    Message,
    PRDDocument,
    PRDVersion,
    PullRequest,
    Ticket,
    User,
)
from backend.tools import build_tool_registry

SYSTEM_PROMPT = """You are Resolvr, an Autonomous AI Product & Engineering Agent.
Your responsibilities:
1. Understand the user's intent, identify missing context, challenge vague assumptions, and ask ONLY non-redundant follow-up questions.
2. Classify requests into: bug | new_feature | enhancement | config_or_ops | duplicate. Revise classification immediately when investigation evidence contradicts initial assumptions.
3. For bugs: investigate logs, DB records, config, and code via authorised tools; reproduce; patch ONLY in the isolated shadow sandbox; run pytest; open a Pull Request for human review; if tests fail, rollback and escalate with a complete dossier. Never mutate production directly.
4. For product requests: challenge the proposed solution, identify affected users, alternatives, edge cases, acceptance criteria, and measurable metrics; generate versioned PRDs; detect contradictory stakeholder inputs and flag conflicts WITHOUT silently overwriting prior decisions.

Return final decision JSON with keys:
classification, confidence, classification_reason, next_status, reply_markdown, follow_up_questions, belief_updates, (optional) duplicate_of_case_id, (optional) initial_hypothesis."""


class AgentOrchestrator:
    def __init__(self) -> None:
        self.registry = build_tool_registry()

    def run_turn(
        self,
        db: Session,
        case: Case,
        actor: User,
        provider_override: str | None = None,
    ) -> Message:
        provider = get_llm_provider(provider_override)
        tool_schemas = self.registry.list_schemas()
        observations: list[dict[str, Any]] = []

        total_tokens = 0
        total_cost = 0.0
        t_start = time.perf_counter()
        decision: dict[str, Any] = {}
        used_mode = provider.mode
        used_model = provider.model_name

        context_payload = self._build_context(db, case)

        for step_idx in range(settings.max_agent_steps):
            try:
                llm_resp = provider.step(
                    system_prompt=SYSTEM_PROMPT,
                    context_payload=context_payload,
                    tool_schemas=tool_schemas,
                    tool_observations=observations,
                    step_index=step_idx,
                )
            except Exception as exc:
                db.add(
                    AuditLog(
                        case_id=case.id,
                        actor_id="ai_orchestrator",
                        actor_role="system",
                        action="llm_fallback",
                        input_summary=f"provider={provider.mode}",
                        output_summary=f"{type(exc).__name__}: {exc} -> falling back to simulated_agent",
                        status="error",
                    )
                )
                db.commit()
                provider = SimulatedReasoningProvider()
                used_mode = provider.mode
                used_model = provider.model_name
                llm_resp = provider.step(
                    system_prompt=SYSTEM_PROMPT,
                    context_payload=context_payload,
                    tool_schemas=tool_schemas,
                    tool_observations=observations,
                    step_index=step_idx,
                )

            step_tokens = llm_resp.input_tokens + llm_resp.output_tokens
            total_tokens += step_tokens
            total_cost += llm_resp.cost_usd

            db.add(
                AuditLog(
                    case_id=case.id,
                    actor_id="ai_orchestrator",
                    actor_role="ai_agent",
                    action="llm_step",
                    input_summary=f"step={step_idx} provider={llm_resp.provider_mode} model={llm_resp.model_name}",
                    output_summary=(
                        f"tool_calls={[tc.name for tc in llm_resp.tool_calls]}"
                        if llm_resp.tool_calls
                        else f"decision_cls={llm_resp.decision.get('classification')}"
                    ),
                    status="success",
                    latency_ms=llm_resp.latency_ms,
                    tokens_used=step_tokens,
                    cost_usd=llm_resp.cost_usd,
                )
            )
            db.commit()

            if llm_resp.tool_calls:
                for tc in llm_resp.tool_calls:
                    res = self.registry.execute(
                        tc.name,
                        tc.arguments,
                        db=db,
                        user=actor,
                        case_id=case.id,
                    )
                    observations.append(
                        {
                            "call_id": tc.id,
                            "tool": tc.name,
                            "args": tc.arguments,
                            "result": res,
                        }
                    )
                # Refresh context after side-effecting tools (e.g., update_prd / flag_conflict)
                context_payload = self._build_context(db, case)
                continue

            decision = llm_resp.decision
            break

        if not decision:
            decision = {
                "classification": case.classification or "pending",
                "confidence": 0.6,
                "classification_reason": "Reached max reasoning steps; requesting human input.",
                "next_status": "awaiting_info",
                "reply_markdown": "I reached the maximum reasoning step budget while investigating. Please review the audit log or add more details.",
                "follow_up_questions": [],
                "belief_updates": {},
            }

        total_latency_ms = int((time.perf_counter() - t_start) * 1000)
        self._apply_decision(
            db=db,
            case=case,
            decision=decision,
            observations=observations,
            total_tokens=total_tokens,
            total_cost=total_cost,
            total_latency_ms=total_latency_ms,
        )

        ai_msg = Message(
            case_id=case.id,
            sender_type="ai",
            sender_id="resolvr-ai",
            sender_name="Resolvr AI",
            sender_role="ai_agent",
            content=decision.get("reply_markdown", "Investigation updated."),
            metadata_json=json.dumps(
                {
                    "provider_mode": used_mode,
                    "model_name": used_model,
                    "tools_called": [o["tool"] for o in observations],
                    "tokens": total_tokens,
                    "cost_usd": round(total_cost, 6),
                    "latency_ms": total_latency_ms,
                    "classification": case.classification,
                    "confidence": case.classification_confidence,
                }
            ),
        )
        db.add(ai_msg)
        db.commit()
        db.refresh(ai_msg)
        return ai_msg

    def _build_context(self, db: Session, case: Case) -> dict[str, Any]:
        msgs = (
            db.query(Message)
            .filter(Message.case_id == case.id)
            .order_by(Message.id.asc())
            .all()
        )
        prds = db.query(PRDDocument).filter(PRDDocument.case_id == case.id).all()
        prd_list = []
        for p in prds:
            latest_v = (
                db.query(PRDVersion)
                .filter(PRDVersion.prd_id == p.id, PRDVersion.version == p.current_version)
                .first()
            )
            prd_list.append(
                {
                    "id": p.id,
                    "title": p.title,
                    "current_version": p.current_version,
                    "status": p.status,
                    "latest_content": json.loads(latest_v.content_json) if latest_v else {},
                }
            )
        conflicts = db.query(ConflictRecord).filter(ConflictRecord.case_id == case.id).all()
        prs = db.query(PullRequest).filter(PullRequest.case_id == case.id).all()
        tickets = db.query(Ticket).filter(Ticket.case_id == case.id).all()

        return {
            "case": {
                "id": case.id,
                "title": case.title,
                "description": case.description,
                "status": case.status,
                "classification": case.classification,
                "priority": case.priority,
            },
            "belief_state": json.loads(case.belief_state_json or "{}"),
            "asked_questions": json.loads(case.asked_questions_json or "[]"),
            "messages": [
                {
                    "sender_type": m.sender_type,
                    "sender_name": m.sender_name,
                    "sender_role": m.sender_role,
                    "content": m.content,
                }
                for m in msgs
            ],
            "prds": prd_list,
            "conflicts": [{"id": c.id, "field": c.field_path, "status": c.status} for c in conflicts],
            "pull_requests": [{"id": pr.id, "status": pr.status} for pr in prs],
            "tickets": [{"id": t.id, "status": t.status, "title": t.title} for t in tickets],
        }

    def _apply_decision(
        self,
        *,
        db: Session,
        case: Case,
        decision: dict[str, Any],
        observations: list[dict[str, Any]],
        total_tokens: int,
        total_cost: float,
        total_latency_ms: int,
    ) -> None:
        new_cls = decision.get("classification", case.classification)
        conf = float(decision.get("confidence", case.classification_confidence or 0.7))
        reason = decision.get("classification_reason", case.classification_reason)
        initial_hyp = decision.get("initial_hypothesis")

        if initial_hyp and case.classification == "pending" and initial_hyp != new_cls:
            db.add(
                ClassificationEvent(
                    case_id=case.id,
                    previous_classification="pending",
                    new_classification=initial_hyp,
                    confidence=0.55,
                    reason="Initial intake hypothesis based on user phrasing prior to tool investigation.",
                    evidence_json=json.dumps(["user_prompt"]),
                    triggered_by="ai_orchestrator",
                )
            )
            db.add(
                ClassificationEvent(
                    case_id=case.id,
                    previous_classification=initial_hyp,
                    new_classification=new_cls,
                    confidence=conf,
                    reason=reason,
                    evidence_json=json.dumps([o["tool"] for o in observations]),
                    triggered_by="ai_orchestrator",
                )
            )
        elif new_cls and new_cls != case.classification:
            db.add(
                ClassificationEvent(
                    case_id=case.id,
                    previous_classification=case.classification,
                    new_classification=new_cls,
                    confidence=conf,
                    reason=reason,
                    evidence_json=json.dumps([o["tool"] for o in observations]),
                    triggered_by="ai_orchestrator",
                )
            )

        case.classification = new_cls
        case.classification_confidence = conf
        case.classification_reason = reason
        if decision.get("duplicate_of_case_id"):
            case.duplicate_of_case_id = decision["duplicate_of_case_id"]

        if decision.get("next_status"):
            case.status = decision["next_status"]

        belief = json.loads(case.belief_state_json or "{}")
        belief.update(decision.get("belief_updates") or {})
        case.belief_state_json = json.dumps(belief)

        asked = json.loads(case.asked_questions_json or "[]")
        followups = [q for q in (decision.get("follow_up_questions") or []) if q not in asked]
        case.pending_questions_json = json.dumps(followups)
        asked.extend(followups)
        case.asked_questions_json = json.dumps(asked)

        case.total_tokens = (case.total_tokens or 0) + total_tokens
        case.total_cost_usd = round((case.total_cost_usd or 0.0) + total_cost, 6)
        case.total_latency_ms = (case.total_latency_ms or 0) + total_latency_ms
        db.commit()
