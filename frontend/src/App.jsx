import React, { useEffect, useState } from "react";
import {
  ChevronDown,
  Check,
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  GitPullRequest,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  Send,
  Settings2,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";
import { apiRequest } from "./api";

function renderInline(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return <code key={idx}>{part.slice(1, -1)}</code>;
    }
    return part;
  });
}

function MarkdownView({ text }) {
  const lines = String(text || "").split("\n");
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (line.trim().startsWith("```")) {
      const codeLines = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i += 1;
      }
      blocks.push(
        <pre key={`code-${i}`} className="codebox">
          {codeLines.join("\n")}
        </pre>
      );
      i += 1;
      continue;
    }
    if (line.startsWith("### ")) {
      blocks.push(<h3 key={`h3-${i}`}>{renderInline(line.slice(4))}</h3>);
    } else if (line.startsWith("#### ")) {
      blocks.push(<h4 key={`h4-${i}`}>{renderInline(line.slice(5))}</h4>);
    } else if (/^\s*[-*]\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*]\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`}>
          {items.map((it, idx) => (
            <li key={idx}>{renderInline(it)}</li>
          ))}
        </ul>
      );
      continue;
    } else if (/^\s*\d+\.\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`}>
          {items.map((it, idx) => (
            <li key={idx}>{renderInline(it)}</li>
          ))}
        </ol>
      );
      continue;
    } else if (line.trim()) {
      blocks.push(<p key={`p-${i}`}>{renderInline(line)}</p>);
    }
    i += 1;
  }

  return <div className="md-body">{blocks}</div>;
}

function DiffViewer({ diff }) {
  const lines = String(diff || "").split("\n");
  return (
    <div className="diff-box">
      {lines.map((ln, idx) => {
        let cls = "diff-line";
        if (ln.startsWith("+") && !ln.startsWith("+++")) cls += " diff-add";
        else if (ln.startsWith("-") && !ln.startsWith("---")) cls += " diff-del";
        else if (ln.startsWith("@@")) cls += " diff-hunk";
        return (
          <div key={idx} className={cls}>
            {ln || " "}
          </div>
        );
      })}
    </div>
  );
}

function PRDStructuredView({ content }) {
  const [raw, setRaw] = useState(false);
  if (!content || typeof content !== "object") return null;

  return (
    <div>
      <div className="row" style={{ justifyContent: "flex-end", marginBottom: 8 }}>
        <button className="btn" style={{ padding: "4px 9px", fontSize: 11.5 }} onClick={() => setRaw(!raw)}>
          {raw ? "Structured View" : "Inspect Raw JSON"}
        </button>
      </div>
      {raw ? (
        <pre className="codebox">{JSON.stringify(content, null, 2)}</pre>
      ) : (
        <div className="grid-2" style={{ gap: 10 }}>
          {Object.entries(content).map(([key, value]) => {
            if (key === "primary_stakeholder") return null;
            const title = key.replace(/_/g, " ");
            return (
              <div key={key} className="prd-section">
                <div className="prd-section-title">{title}</div>
                {Array.isArray(value) ? (
                  <ul style={{ margin: 0, paddingLeft: 16 }}>
                    {value.map((item, idx) => (
                      <li key={idx}>{typeof item === "object" ? JSON.stringify(item) : String(item)}</li>
                    ))}
                  </ul>
                ) : typeof value === "object" && value !== null ? (
                  <pre className="codebox" style={{ margin: 0 }}>{JSON.stringify(value, null, 2)}</pre>
                ) : (
                  <div>{String(value)}</div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function RoleSwitcher({ users, userId, onChange }) {
  const [open, setOpen] = useState(false);
  const active = users.find((u) => u.id === userId);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    const onClick = (e) => {
      if (!e.target.closest(".role-dropdown")) setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onClick);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  return (
    <div className="role-dropdown">
      <button
        type="button"
        className={`role-trigger ${open ? "open" : ""}`}
        onClick={() => setOpen((v) => !v)}
        title="Switch active RBAC user role"
      >
        <ShieldCheck size={15} color="#818cf8" />
        <span className="role-trigger-name">{active ? active.name : "Select Role"}</span>
        {active && <span className={`role-tag role-tag-${active.role}`}>{active.role}</span>}
        <ChevronDown size={14} className={`role-chevron ${open ? "rotated" : ""}`} />
      </button>

      {open && (
        <div className="role-menu">
          <div className="role-menu-header">Active RBAC Persona</div>
          {users.map((u) => {
            const isSelected = u.id === userId;
            return (
              <button
                key={u.id}
                type="button"
                className={`role-option ${isSelected ? "selected" : ""}`}
                onClick={() => {
                  onChange(u.id);
                  setOpen(false);
                }}
              >
                <div style={{ textAlign: "left" }}>
                  <div className="role-option-name">{u.name}</div>
                  <div className="role-option-team">{u.team}</div>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <span className={`role-tag role-tag-${u.role}`}>{u.role}</span>
                  {isSelected && <Check size={14} color="#818cf8" />}
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("cases");
  const [users, setUsers] = useState([]);
  const [userId, setUserId] = useState("user-ops-1");
  const [scenarios, setScenarios] = useState([]);
  const [cases, setCases] = useState([]);
  const [caseFilter, setCaseFilter] = useState("");
  const [clsFilter, setClsFilter] = useState("");
  const [selectedCaseId, setSelectedCaseId] = useState(null);
  const [caseDetail, setCaseDetail] = useState(null);

  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newPriority, setNewPriority] = useState("P2");

  const [replyText, setReplyText] = useState("");
  const [asStakeholder, setAsStakeholder] = useState(false);
  const [stakeholderName, setStakeholderName] = useState("Compliance Lead (Arjun)");
  const [followupReply, setFollowupReply] = useState({});

  const [prds, setPrds] = useState([]);
  const [conflictNotes, setConflictNotes] = useState({});
  const [prs, setPrs] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [knowledge, setKnowledge] = useState({ entries: [], feedback: [] });

  const [obsSummary, setObsSummary] = useState(null);
  const [sandboxStatus, setSandboxStatus] = useState(null);
  const [simScenario, setSimScenario] = useState("dashboard");
  const [simParamsText, setSimParamsText] = useState('{"date": "2026-12-12", "region": "West"}');
  const [simOutput, setSimOutput] = useState(null);

  const [llmSettings, setLlmSettings] = useState(null);
  const [llmForm, setLlmForm] = useState({ llm_provider: "auto", openai_model: "gpt-4o-mini", gemini_model: "gemini-2.0-flash", max_agent_steps: 8, openai_api_key: "", gemini_api_key: "" });

  const [evalRuns, setEvalRuns] = useState([]);
  const [customEvalPrompt, setCustomEvalPrompt] = useState("");
  const [customEvalCls, setCustomEvalCls] = useState("bug");
  const [customEvalStatus, setCustomEvalStatus] = useState("escalated");

  const [kbTitle, setKbTitle] = useState("");
  const [kbKind, setKbKind] = useState("business_rule");
  const [kbSummary, setKbSummary] = useState("");
  const [kbContent, setKbContent] = useState("");

  const [fbCaseId, setFbCaseId] = useState("");
  const [fbType, setFbType] = useState("classification_override");
  const [fbExpected, setFbExpected] = useState("");
  const [fbNotes, setFbNotes] = useState("");

  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState(null);

  const activeUser = users.find((u) => u.id === userId);

  function notify(type, text) {
    setBanner({ type, text });
    setTimeout(() => setBanner(null), 6500);
  }

  async function refreshAll(targetCaseId = selectedCaseId) {
    try {
      const [uList, cList, scList, llmCfg] = await Promise.all([
        apiRequest("/api/users", { userId }),
        apiRequest("/api/cases", { userId }),
        apiRequest("/api/scenarios", { userId }),
        apiRequest("/api/settings/llm", { userId }),
      ]);
      setUsers(uList);
      setCases(cList);
      setScenarios(scList);
      setLlmSettings(llmCfg);
      setLlmForm((prev) => ({
        ...prev,
        llm_provider: llmCfg.llm_provider,
        openai_model: llmCfg.openai_model,
        gemini_model: llmCfg.gemini_model,
        max_agent_steps: llmCfg.max_agent_steps,
      }));

      const cid = targetCaseId || (cList[0] ? cList[0].id : null);
      if (cid) {
        setSelectedCaseId(cid);
        setCaseDetail(await apiRequest(`/api/cases/${cid}`, { userId }));
      } else {
        setCaseDetail(null);
      }
    } catch (err) {
      notify("err", err.message);
    }
  }

  async function loadTabData(activeTab) {
    try {
      if (activeTab === "prds") {
        setPrds(await apiRequest("/api/prds", { userId }));
      } else if (activeTab === "eng") {
        const [p, t] = await Promise.all([
          apiRequest("/api/prs", { userId }),
          apiRequest("/api/tickets", { userId }),
        ]);
        setPrs(p);
        setTickets(t);
      } else if (activeTab === "kb") {
        setKnowledge(await apiRequest("/api/knowledge", { userId }));
      } else if (activeTab === "obs") {
        const [s, sb, ev, llmCfg] = await Promise.all([
          apiRequest("/api/observability/summary", { userId }),
          apiRequest("/api/sandbox/status", { userId }),
          apiRequest("/api/evals", { userId }),
          apiRequest("/api/settings/llm", { userId }),
        ]);
        setObsSummary(s);
        setSandboxStatus(sb);
        setEvalRuns(ev);
        setLlmSettings(llmCfg);
      }
    } catch (err) {
      notify("err", err.message);
    }
  }

  useEffect(() => {
    refreshAll();
  }, [userId]);

  useEffect(() => {
    loadTabData(tab);
  }, [tab, userId]);

  async function selectCase(cid) {
    setSelectedCaseId(cid);
    try {
      setCaseDetail(await apiRequest(`/api/cases/${cid}`, { userId }));
    } catch (err) {
      notify("err", err.message);
    }
  }

  async function handleCreateCase(desc, title = null, priority = newPriority) {
    if (!desc.trim()) return;
    setBusy(true);
    try {
      const detail = await apiRequest("/api/cases", {
        method: "POST",
        userId,
        body: { title: title || undefined, description: desc, priority },
      });
      setNewTitle("");
      setNewDesc("");
      setTab("cases");
      await refreshAll(detail.case.id);
      notify("ok", `Case ${detail.case.id} analyzed (${detail.case.classification} -> ${detail.case.status})`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSendMessage(e) {
    e.preventDefault();
    if (!replyText.trim() || !selectedCaseId) return;
    setBusy(true);
    try {
      const detail = await apiRequest(`/api/cases/${selectedCaseId}/messages`, {
        method: "POST",
        userId,
        body: {
          content: replyText,
          as_stakeholder: asStakeholder,
          stakeholder_name: asStakeholder ? stakeholderName : undefined,
          stakeholder_role: asStakeholder ? "stakeholder" : undefined,
        },
      });
      setReplyText("");
      setCaseDetail(detail);
      await refreshAll(selectedCaseId);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleFollowup() {
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const res = await apiRequest(`/api/cases/${selectedCaseId}/followup`, { method: "POST", userId });
      await selectCase(selectedCaseId);
      notify("ok", `Follow-up ${res.followup_id} sent to ${res.target_role}`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRespondFollowup(fuId) {
    const text = followupReply[fuId];
    if (!text || !text.trim()) return;
    setBusy(true);
    try {
      await apiRequest(`/api/cases/${selectedCaseId}/followups/${fuId}/respond`, {
        method: "POST",
        userId,
        body: { response_text: text },
      });
      setFollowupReply((prev) => ({ ...prev, [fuId]: "" }));
      await selectCase(selectedCaseId);
      notify("ok", `Follow-up ${fuId} marked responded.`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleValidate(ok) {
    if (!selectedCaseId) return;
    const notes = ok ? "Verified in FinCollect." : "Issue still reproduces in production.";
    setBusy(true);
    try {
      const res = await apiRequest(`/api/cases/${selectedCaseId}/validate`, {
        method: "POST",
        userId,
        body: { resolved_satisfactorily: ok, notes },
      });
      await refreshAll(selectedCaseId);
      notify("ok", `Case status -> ${res.status}`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleResolveConflict(conflictId, choice) {
    const customNote = conflictNotes[conflictId];
    const notes =
      customNote && customNote.trim()
        ? customNote.trim()
        : choice === "A"
        ? "Approved Position A."
        : choice === "B"
        ? "Approved Position B."
        : "Resolved via RBAC-gated compromise.";
    setBusy(true);
    try {
      await apiRequest(`/api/conflicts/${conflictId}/resolve`, {
        method: "POST",
        userId,
        body: { chosen_position: choice, resolution_notes: notes },
      });
      await loadTabData("prds");
      await refreshAll(selectedCaseId);
      notify("ok", `Conflict ${conflictId} resolved (${choice}).`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleApprovePrd(prdId) {
    setBusy(true);
    try {
      const res = await apiRequest(`/api/prds/${prdId}/approve`, { method: "POST", userId });
      await loadTabData("prds");
      await refreshAll(selectedCaseId);
      notify("ok", `PRD ${prdId} approved! Created ticket ${res.ticket_id}`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleReviewPr(prId, decision) {
    setBusy(true);
    try {
      const res = await apiRequest(`/api/prs/${prId}/review`, {
        method: "POST",
        userId,
        body: { decision, comment: `${decision} by ${activeUser?.name}` },
      });
      await loadTabData("eng");
      await refreshAll(selectedCaseId);
      notify("ok", `PR ${prId} -> ${res.status}`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleUpdateTicket(ticketId, status) {
    setBusy(true);
    try {
      await apiRequest(`/api/tickets/${ticketId}`, {
        method: "PATCH",
        userId,
        body: { status },
      });
      await loadTabData("eng");
      notify("ok", `Ticket ${ticketId} -> ${status}`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRunEvals() {
    setBusy(true);
    try {
      const extraCases = customEvalPrompt.trim()
        ? [
            {
              id: `CUSTOM-${Date.now().toString().slice(-4)}`,
              name: `Custom Unseen Case: ${customEvalPrompt.slice(0, 42)}`,
              turns: [{ content: customEvalPrompt.trim() }],
              expected_classification: customEvalCls,
              expected_status: customEvalStatus,
            },
          ]
        : null;
      const res = await apiRequest("/api/evals/run", {
        method: "POST",
        userId,
        body: extraCases ? { cases: extraCases } : undefined,
      });
      await loadTabData("obs");
      notify("ok", `Eval Run ${res.id}: ${res.passed_cases}/${res.total_cases} passed (avg ${res.avg_score})`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSimulateSandbox(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const parsedParams = JSON.parse(simParamsText || "{}");
      const res = await apiRequest("/api/sandbox/simulate", {
        method: "POST",
        userId,
        body: { scenario: simScenario, params: parsedParams },
      });
      setSimOutput(res);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveLlmSettings(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiRequest("/api/settings/llm", {
        method: "POST",
        userId,
        body: llmForm,
      });
      setLlmSettings(res);
      await loadTabData("obs");
      notify("ok", `Active provider: ${res.active_mode} (${res.active_model})`);
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateKnowledge(e) {
    e.preventDefault();
    if (!kbTitle.trim() || !kbContent.trim()) return;
    setBusy(true);
    try {
      await apiRequest("/api/knowledge", {
        method: "POST",
        userId,
        body: { kind: kbKind, title: kbTitle, summary: kbSummary || kbTitle, content: kbContent, tags: [] },
      });
      setKbTitle("");
      setKbSummary("");
      setKbContent("");
      await loadTabData("kb");
      notify("ok", "Knowledge entry added dynamically.");
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleResetSandbox() {
    setBusy(true);
    try {
      await apiRequest("/api/sandbox/reset", { method: "POST", userId });
      if (tab === "obs") await loadTabData("obs");
      notify("ok", "FinCollect sandbox restored dynamically from git baseline.");
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleFeedbackSubmit(e) {
    e.preventDefault();
    const targetCase = fbCaseId || selectedCaseId;
    if (!targetCase || !fbExpected.trim()) return;
    setBusy(true);
    try {
      await apiRequest("/api/feedback", {
        method: "POST",
        userId,
        body: {
          case_id: targetCase,
          feedback_type: fbType,
          expected_value: fbExpected,
          actual_value: caseDetail?.case?.classification || "unknown",
          notes: fbNotes || "Human feedback correction",
        },
      });
      setFbExpected("");
      setFbNotes("");
      await loadTabData("kb");
      await refreshAll(targetCase);
      notify("ok", "Feedback recorded and persisted to Knowledge Base.");
    } catch (err) {
      notify("err", err.message);
    } finally {
      setBusy(false);
    }
  }

  const filteredCases = cases.filter((c) => {
    const matchesText =
      !caseFilter ||
      c.title.toLowerCase().includes(caseFilter.toLowerCase()) ||
      c.description.toLowerCase().includes(caseFilter.toLowerCase()) ||
      c.id.toLowerCase().includes(caseFilter.toLowerCase());
    const matchesCls = !clsFilter || c.classification === clsFilter;
    return matchesText && matchesCls;
  });

  return (
    <div>
      {/* Sticky Glass Top Bar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-logo">
            <Bot size={18} color="#fff" />
          </div>
          <div>
            <span>CredSolve · Resolvr</span>
            <span className="brand-sub">
              {llmSettings ? `${llmSettings.active_mode} · ${llmSettings.active_model}` : "Autonomous AI Agent"}
            </span>
          </div>
        </div>

        <nav className="nav-tabs">
          <button className={`tab-btn ${tab === "cases" ? "active" : ""}`} onClick={() => setTab("cases")}>
            <Sparkles size={14} /> Cases & Agent
          </button>
          <button className={`tab-btn ${tab === "prds" ? "active" : ""}`} onClick={() => setTab("prds")}>
            <FileText size={14} /> PRDs & Conflicts
          </button>
          <button className={`tab-btn ${tab === "eng" ? "active" : ""}`} onClick={() => setTab("eng")}>
            <GitPullRequest size={14} /> PRs & Tickets
          </button>
          <button className={`tab-btn ${tab === "kb" ? "active" : ""}`} onClick={() => setTab("kb")}>
            <Database size={14} /> Knowledge & Feedback
          </button>
          <button className={`tab-btn ${tab === "obs" ? "active" : ""}`} onClick={() => setTab("obs")}>
            <Activity size={14} /> Observability & Evals
          </button>
        </nav>

        <div className="controls">
          {busy && (
            <span className="badge badge-status">
              <Loader2 size={12} /> Running Agent...
            </span>
          )}
          <RoleSwitcher users={users} userId={userId} onChange={setUserId} />
          <button className="btn" onClick={handleResetSandbox} disabled={busy} title="Restore FinCollect sandbox baseline">
            <RotateCcw size={14} /> Reset Sandbox
          </button>
        </div>
      </header>

      {/* Dynamic Scenarios Quick Launcher (fetched from /api/scenarios) */}
      <div className="demo-strip">
        <span className="demo-label">Live Scenarios:</span>
        {scenarios.map((s) => (
          <button
            key={s.id}
            className="chip-btn"
            disabled={busy}
            onClick={() => handleCreateCase(s.description, s.title)}
          >
            + {s.id}: {s.title}
          </button>
        ))}
      </div>

      {banner && (
        <div className={`alert-banner ${banner.type === "err" ? "alert-err" : "alert-ok"}`}>
          <span>{banner.text}</span>
          <button className="btn" style={{ padding: "4px 10px" }} onClick={() => setBanner(null)}>
            Dismiss
          </button>
        </div>
      )}

      {/* TAB 1: CASES & AGENT */}
      {tab === "cases" && (
        <div className="workspace-grid">
          {/* Left: New Request & Dynamic Case Filter */}
          <div className="pane">
            <div className="card">
              <div style={{ fontWeight: 600, marginBottom: 8 }}>Raise Problem or Feature Request</div>
              <div className="row" style={{ marginBottom: 8 }}>
                <input
                  style={{ flex: 1, padding: "6px 9px" }}
                  placeholder="Optional title..."
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                />
                <select value={newPriority} onChange={(e) => setNewPriority(e.target.value)} style={{ padding: "6px 8px" }}>
                  <option value="P1">P1</option>
                  <option value="P2">P2</option>
                  <option value="P3">P3</option>
                </select>
              </div>
              <textarea
                rows={3}
                style={{ width: "100%", marginBottom: 9, resize: "vertical" }}
                placeholder="Describe any bug, ops restriction, or product idea in plain English..."
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
              <button
                className="btn btn-primary"
                style={{ width: "100%", justifyContent: "center" }}
                disabled={busy || !newDesc.trim()}
                onClick={() => handleCreateCase(newDesc, newTitle, newPriority)}
              >
                <Send size={14} /> Submit to Resolvr AI
              </button>
            </div>

            <div className="row" style={{ marginBottom: 8 }}>
              <input
                style={{ flex: 1, padding: "5px 9px" }}
                placeholder="Search cases..."
                value={caseFilter}
                onChange={(e) => setCaseFilter(e.target.value)}
              />
              <select value={clsFilter} onChange={(e) => setClsFilter(e.target.value)} style={{ padding: "5px 8px" }}>
                <option value="">All Types</option>
                <option value="bug">bug</option>
                <option value="new_feature">new_feature</option>
                <option value="enhancement">enhancement</option>
                <option value="config_or_ops">config_or_ops</option>
                <option value="duplicate">duplicate</option>
              </select>
              <button className="btn" style={{ padding: "5px 8px" }} onClick={() => refreshAll()}>
                <RefreshCw size={12} />
              </button>
            </div>

            {filteredCases.map((c) => (
              <div
                key={c.id}
                className={`case-item ${selectedCaseId === c.id ? "selected" : ""}`}
                onClick={() => selectCase(c.id)}
              >
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 5 }}>
                  <code style={{ fontSize: 11.5, color: "#93c5fd" }}>{c.id} · {c.priority}</code>
                  <span className={`badge badge-${c.classification}`}>{c.classification}</span>
                </div>
                <div style={{ fontWeight: 600, marginBottom: 6, color: "#f8fafc" }}>{c.title}</div>
                <div className="row" style={{ justifyContent: "space-between", fontSize: 11.5 }}>
                  <span className="badge badge-status">{c.status}</span>
                  <span className="muted">
                    {c.total_latency_ms}ms · ${c.total_cost_usd}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Center: Conversation & Lifecycle Controls */}
          <div className="pane" style={{ display: "flex", flexDirection: "column" }}>
            {!caseDetail ? (
              <div className="hero-empty">
                <div className="brand-logo" style={{ width: 48, height: 48, margin: "0 auto 14px", borderRadius: 14 }}>
                  <Bot size={24} color="#fff" />
                </div>
                <h2 style={{ margin: "0 0 8px", fontSize: 22 }}>Autonomous Product & Engineering Control Plane</h2>
                <p className="muted" style={{ margin: "0 auto", maxWidth: 560 }}>
                  Submit any unseen request on the left or launch a scenario fetched live from the benchmark engine below.
                  Resolvr dynamically inspects FinCollect DB tables, logs, configs, and source code before acting.
                </p>
                <div className="hero-grid">
                  {scenarios.map((s) => (
                    <div key={s.id} className="hero-card" onClick={() => handleCreateCase(s.description, s.title)}>
                      <div className="badge badge-status" style={{ marginBottom: 8 }}>{s.tag}</div>
                      <div style={{ fontWeight: 600, marginBottom: 5 }}>{s.title}</div>
                      <div className="muted" style={{ fontSize: 12 }}>{s.description}</div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <>
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <div>
                      <div className="row" style={{ marginBottom: 4 }}>
                        <code style={{ color: "#93c5fd", fontSize: 12 }}>{caseDetail.case.id}</code>
                        <span className={`badge badge-${caseDetail.case.classification}`}>
                          {caseDetail.case.classification}
                        </span>
                        <span className="badge badge-status">{caseDetail.case.status}</span>
                      </div>
                      <h3 style={{ margin: 0, fontSize: 16 }}>{caseDetail.case.title}</h3>
                      <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                        Confidence: {Math.round(caseDetail.case.classification_confidence * 100)}% · Reopens:{" "}
                        {caseDetail.case.reopen_count} · Tokens: {caseDetail.case.total_tokens}
                      </div>
                    </div>
                    <div className="row">
                      <button className="btn" onClick={handleFollowup} disabled={busy}>
                        Follow-Up
                      </button>
                      <button className="btn btn-green" onClick={() => handleValidate(true)} disabled={busy}>
                        Validate Resolved
                      </button>
                      <button className="btn btn-amber" onClick={() => handleValidate(false)} disabled={busy}>
                        Reopen
                      </button>
                    </div>
                  </div>
                  {caseDetail.case.blocker_reason && (
                    <div
                      style={{
                        marginTop: 10,
                        padding: "7px 10px",
                        borderRadius: 8,
                        background: "rgba(245, 158, 11, 0.12)",
                        border: "1px solid rgba(245, 158, 11, 0.3)",
                        color: "#fde68a",
                        fontSize: 12,
                      }}
                    >
                      <AlertTriangle size={13} style={{ verticalAlign: "middle", marginRight: 6 }} />
                      <strong>Blocker:</strong> {caseDetail.case.blocker_reason}
                    </div>
                  )}
                </div>

                <div style={{ flex: 1, overflowY: "auto", marginBottom: 12, paddingRight: 4 }}>
                  {caseDetail.messages.map((m) => (
                    <div key={m.id} className={`msg-bubble msg-${m.sender_type}`}>
                      <div className="msg-header">
                        <span>
                          <strong style={{ color: "#f8fafc" }}>{m.sender_name}</strong> · {m.sender_role}
                        </span>
                        <div className="row" style={{ gap: 5 }}>
                          {m.metadata?.provider_mode && (
                            <span className="badge badge-duplicate">{m.metadata.provider_mode}</span>
                          )}
                          {m.metadata?.tools_called?.slice(0, 4).map((t, idx) => (
                            <span key={idx} className="tool-chip">
                              <Wrench size={10} /> {t}
                            </span>
                          ))}
                          {m.metadata?.tools_called?.length > 4 && (
                            <span className="muted">+{m.metadata.tools_called.length - 4} more</span>
                          )}
                        </div>
                      </div>
                      <MarkdownView text={m.content} />
                    </div>
                  ))}
                </div>

                <form onSubmit={handleSendMessage} className="card" style={{ marginBottom: 0 }}>
                  <div className="row" style={{ marginBottom: 8, justifyContent: "space-between" }}>
                    <label className="row" style={{ fontSize: 12, cursor: "pointer", color: "var(--text-soft)" }}>
                      <input
                        type="checkbox"
                        checked={asStakeholder}
                        onChange={(e) => setAsStakeholder(e.target.checked)}
                      />
                      Send as Second Stakeholder (Conflict Test)
                    </label>
                    {asStakeholder && (
                      <input
                        style={{ width: 220, padding: "5px 9px" }}
                        value={stakeholderName}
                        onChange={(e) => setStakeholderName(e.target.value)}
                        placeholder="Stakeholder name"
                      />
                    )}
                  </div>
                  <div className="row">
                    <input
                      style={{ flex: 1 }}
                      placeholder={
                        asStakeholder
                          ? "Enter contradictory or stakeholder-specific requirement..."
                          : "Answer the AI's follow-up questions or add new context..."
                      }
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                    />
                    <button className="btn btn-primary" type="submit" disabled={busy || !replyText.trim()}>
                      <Send size={14} /> Send
                    </button>
                  </div>
                </form>
              </>
            )}
          </div>

          {/* Right: Live AI Brain Inspector */}
          <div className="pane">
            {!caseDetail ? (
              <div className="card muted">
                Select a case to inspect its live classification timeline, belief state, Pull Requests, follow-ups, and tool audit logs.
              </div>
            ) : (
              <>
                <div className="card">
                  <div className="row" style={{ marginBottom: 6 }}>
                    <Cpu size={14} color="#818cf8" />
                    <strong>Classification & Revision Trail</strong>
                  </div>
                  <div className="confidence-bar">
                    <div
                      className="confidence-fill"
                      style={{ width: `${Math.round(caseDetail.case.classification_confidence * 100)}%` }}
                    />
                  </div>
                  <div style={{ fontSize: 12, marginBottom: 8, color: "var(--text-soft)" }}>
                    {caseDetail.case.classification_reason}
                  </div>
                  {caseDetail.classification_events.map((ev) => (
                    <div
                      key={ev.id}
                      style={{ fontSize: 11.5, borderTop: "1px solid var(--border)", paddingTop: 7, marginTop: 7 }}
                    >
                      <div className="row" style={{ gap: 5, marginBottom: 3 }}>
                        <span className="badge badge-duplicate">{ev.previous_classification}</span>
                        <ArrowRight size={12} color="#8b9bb4" />
                        <span className={`badge badge-${ev.new_classification}`}>{ev.new_classification}</span>
                        <span className="muted">({Math.round(ev.confidence * 100)}%)</span>
                      </div>
                      <div className="muted">{ev.reason}</div>
                    </div>
                  ))}
                </div>

                <div className="card">
                  <strong>Belief State & Context Memory</strong>
                  <pre className="codebox">{JSON.stringify(caseDetail.belief_state, null, 2)}</pre>
                </div>

                {caseDetail.pull_requests.length > 0 && (
                  <div className="card">
                    <strong>Linked Pull Requests</strong>
                    {caseDetail.pull_requests.map((pr) => (
                      <div key={pr.id} style={{ marginTop: 8, fontSize: 12 }}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <strong>{pr.id}</strong>
                          <span className="badge badge-status">{pr.status}</span>
                        </div>
                        <div className="muted" style={{ marginTop: 3 }}>
                          pytest: {pr.test_passed ? "PASSED" : "FAILED"} · <code>{pr.target_file}</code>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {caseDetail.follow_ups.length > 0 && (
                  <div className="card">
                    <strong>Tracked Follow-Ups ({caseDetail.follow_ups.length})</strong>
                    {caseDetail.follow_ups.map((f) => (
                      <div
                        key={f.id}
                        style={{ fontSize: 12, borderTop: "1px solid var(--border)", paddingTop: 7, marginTop: 7 }}
                      >
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <strong>{f.id} → {f.target_user}</strong>
                          <span className="badge badge-status">{f.status}</span>
                        </div>
                        <div className="muted" style={{ marginTop: 3 }}>{f.message}</div>
                        {f.response_text && <div style={{ color: "#6ee7b7", marginTop: 3 }}>Response: {f.response_text}</div>}
                        {f.status === "pending" && (
                          <div className="row" style={{ marginTop: 6 }}>
                            <input
                              style={{ flex: 1, padding: "4px 7px", fontSize: 11.5 }}
                              placeholder="Stakeholder response..."
                              value={followupReply[f.id] || ""}
                              onChange={(e) => setFollowupReply((p) => ({ ...p, [f.id]: e.target.value }))}
                            />
                            <button className="btn" style={{ padding: "4px 8px", fontSize: 11.5 }} onClick={() => handleRespondFollowup(f.id)}>
                              Reply
                            </button>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                <div className="card">
                  <strong>Tool & Audit Trace ({caseDetail.audit_logs.length})</strong>
                  {caseDetail.audit_logs.slice(0, 14).map((l) => (
                    <div
                      key={l.id}
                      style={{ fontSize: 11.5, borderTop: "1px solid var(--border)", paddingTop: 7, marginTop: 7 }}
                    >
                      <div className="row" style={{ justifyContent: "space-between" }}>
                        <code>{l.tool_name || l.action}</code>
                        <span className={l.status === "error" || l.status === "denied" ? "badge badge-bug" : "badge badge-ok"}>
                          {l.status} · {l.latency_ms}ms
                        </span>
                      </div>
                      <div className="muted" style={{ marginTop: 2 }}>{l.output_summary.slice(0, 150)}</div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: PRDs & CONFLICTS */}
      {tab === "prds" && (
        <div className="page-wrap">
          <h2 style={{ marginTop: 0 }}>Product Requirement Documents & Stakeholder Conflicts</h2>
          {prds.length === 0 && (
            <div className="card muted">No PRDs created yet. Launch a product requirement scenario or submit a feature request.</div>
          )}
          {prds.map((prd) => (
            <div key={prd.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
                <div>
                  <div className="row" style={{ marginBottom: 4 }}>
                    <code style={{ color: "#93c5fd" }}>{prd.id}</code>
                    <span className="badge badge-status">v{prd.current_version}</span>
                    <span className={`badge ${prd.status === "approved" ? "badge-ok" : prd.status === "conflict_blocked" ? "badge-bug" : "badge-config_or_ops"}`}>
                      {prd.status}
                    </span>
                  </div>
                  <h3 style={{ margin: 0 }}>{prd.title}</h3>
                  <div className="muted" style={{ fontSize: 12, marginTop: 3 }}>
                    Case: {prd.case_id}
                    {prd.approved_by && ` · Approved by ${prd.approved_by}`}
                  </div>
                </div>
                <button
                  className="btn btn-green"
                  disabled={busy || prd.status === "approved"}
                  onClick={() => handleApprovePrd(prd.id)}
                >
                  <CheckCircle2 size={14} /> Approve PRD & Create Tickets
                </button>
              </div>

              {prd.conflicts
                .filter((c) => c.status === "open")
                .map((c) => (
                  <div
                    key={c.id}
                    className="card"
                    style={{ borderColor: "rgba(245, 158, 11, 0.5)", background: "rgba(42, 29, 12, 0.55)" }}
                  >
                    <div style={{ fontWeight: 700, color: "#fde68a", marginBottom: 10 }}>
                      <AlertTriangle size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
                      Open Stakeholder Conflict ({c.id}) — Field: <code>{c.field_path}</code>
                    </div>
                    <div className="grid-2" style={{ marginBottom: 10 }}>
                      <div className="card" style={{ marginBottom: 0 }}>
                        <div className="badge badge-status" style={{ marginBottom: 6 }}>Position A · {c.stakeholder_a}</div>
                        <div>{c.position_a}</div>
                      </div>
                      <div className="card" style={{ marginBottom: 0 }}>
                        <div className="badge badge-new_feature" style={{ marginBottom: 6 }}>Position B · {c.stakeholder_b}</div>
                        <div>{c.position_b}</div>
                      </div>
                    </div>
                    <input
                      style={{ width: "100%", marginBottom: 10 }}
                      placeholder="Optional custom resolution decision / rationale..."
                      value={conflictNotes[c.id] || ""}
                      onChange={(e) => setConflictNotes((p) => ({ ...p, [c.id]: e.target.value }))}
                    />
                    <div className="row">
                      <button className="btn btn-primary" disabled={busy} onClick={() => handleResolveConflict(c.id, "A")}>
                        Choose Position A
                      </button>
                      <button className="btn btn-primary" disabled={busy} onClick={() => handleResolveConflict(c.id, "B")}>
                        Choose Position B
                      </button>
                      <button className="btn btn-amber" disabled={busy} onClick={() => handleResolveConflict(c.id, "custom")}>
                        Apply Custom Resolution
                      </button>
                    </div>
                  </div>
                ))}

              {prd.versions.map((v) => (
                <div key={v.version} style={{ marginTop: 14, borderTop: "1px solid var(--border)", paddingTop: 12 }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                    <strong>Version {v.version} ({v.author_type})</strong>
                    <span className="muted" style={{ fontSize: 12 }}>{v.change_summary}</span>
                  </div>
                  <PRDStructuredView content={v.content} />
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: PRs & TICKETS */}
      {tab === "eng" && (
        <div className="page-wrap">
          <h2 style={{ marginTop: 0 }}>Autonomous Pull Requests & Engineering Tickets</h2>
          <h3>Pull Requests ({prs.length})</h3>
          {prs.length === 0 && <div className="card muted">No autonomous Pull Requests yet.</div>}
          {prs.map((pr) => (
            <div key={pr.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <div>
                  <div className="row" style={{ marginBottom: 4 }}>
                    <strong>{pr.id}</strong>
                    <code>{pr.branch_name}</code>
                    <ArrowRight size={12} color="#8b9bb4" />
                    <code>{pr.target_file}</code>
                  </div>
                  <div className="muted">{pr.summary}</div>
                </div>
                <div className="row">
                  <span className={`badge ${pr.test_passed ? "badge-ok" : "badge-bug"}`}>
                    pytest: {pr.test_passed ? "PASSED" : "FAILED"}
                  </span>
                  <span className="badge badge-status">{pr.status}</span>
                  {pr.status === "pending_review" && (
                    <>
                      <button className="btn btn-green" disabled={busy} onClick={() => handleReviewPr(pr.id, "approve_and_merge")}>
                        Approve & Merge
                      </button>
                      <button className="btn btn-red" disabled={busy} onClick={() => handleReviewPr(pr.id, "reject")}>
                        Reject
                      </button>
                    </>
                  )}
                </div>
              </div>
              <DiffViewer diff={pr.diff_text} />
              <details style={{ marginTop: 8 }}>
                <summary className="muted" style={{ cursor: "pointer" }}>
                  View pytest output ({pr.test_command})
                </summary>
                <pre className="codebox">{pr.test_output}</pre>
              </details>
            </div>
          ))}

          <h3>Tickets & Escalations ({tickets.length})</h3>
          {tickets.length === 0 && <div className="card muted">No tickets created yet.</div>}
          {tickets.map((t) => (
            <div key={t.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                <strong>{t.id} · {t.title}</strong>
                <div className="row">
                  <span className="badge badge-status">{t.ticket_type}</span>
                  <span className="badge badge-config_or_ops">{t.priority}</span>
                  <select
                    value={t.status}
                    disabled={busy}
                    onChange={(e) => handleUpdateTicket(t.id, e.target.value)}
                    style={{ padding: "3px 7px", fontSize: 11.5 }}
                  >
                    <option value="open">open</option>
                    <option value="in_progress">in_progress</option>
                    <option value="blocked">blocked</option>
                    <option value="in_review">in_review</option>
                    <option value="done">done</option>
                    <option value="reopened">reopened</option>
                  </select>
                </div>
              </div>
              <div className="muted" style={{ marginBottom: 8 }}>
                Case: {t.case_id} · Assignee: {t.assignee_role}
              </div>
              <MarkdownView text={t.description} />
            </div>
          ))}
        </div>
      )}

      {/* TAB 4: KNOWLEDGE & FEEDBACK */}
      {tab === "kb" && (
        <div className="page-wrap">
          <h2 style={{ marginTop: 0 }}>Knowledge Base & Continuous Learning</h2>
          <div className="grid-2" style={{ marginBottom: 16 }}>
            <form onSubmit={handleFeedbackSubmit} className="card">
              <h3 style={{ marginTop: 0 }}>Submit Human Feedback / AI Override</h3>
              <div style={{ display: "grid", gap: 9 }}>
                <select value={fbCaseId || selectedCaseId || ""} onChange={(e) => setFbCaseId(e.target.value)}>
                  <option value="">Select Case...</option>
                  {cases.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.id}: {c.title}
                    </option>
                  ))}
                </select>
                <select value={fbType} onChange={(e) => setFbType(e.target.value)}>
                  <option value="classification_override">classification_override</option>
                  <option value="prd_correction">prd_correction</option>
                  <option value="fix_rejected">fix_rejected</option>
                  <option value="positive">positive</option>
                </select>
                <input
                  placeholder="Expected classification / outcome (e.g., config_or_ops)"
                  value={fbExpected}
                  onChange={(e) => setFbExpected(e.target.value)}
                />
                <textarea
                  rows={2}
                  placeholder="Reasoning or organization rule to persist..."
                  value={fbNotes}
                  onChange={(e) => setFbNotes(e.target.value)}
                />
                <button className="btn btn-primary" type="submit" disabled={busy}>
                  Record Feedback to KB
                </button>
              </div>
            </form>

            <form onSubmit={handleCreateKnowledge} className="card">
              <h3 style={{ marginTop: 0 }}>Add Dynamic Organization Knowledge</h3>
              <div style={{ display: "grid", gap: 9 }}>
                <select value={kbKind} onChange={(e) => setKbKind(e.target.value)}>
                  <option value="business_rule">business_rule</option>
                  <option value="product_doc">product_doc</option>
                  <option value="resolved_bug">resolved_bug</option>
                  <option value="historical_prd">historical_prd</option>
                </select>
                <input placeholder="Knowledge title..." value={kbTitle} onChange={(e) => setKbTitle(e.target.value)} />
                <input placeholder="Short summary..." value={kbSummary} onChange={(e) => setKbSummary(e.target.value)} />
                <textarea rows={2} placeholder="Detailed rule or specification..." value={kbContent} onChange={(e) => setKbContent(e.target.value)} />
                <button className="btn btn-green" type="submit" disabled={busy}>
                  <Plus size={14} /> Add Knowledge Entry
                </button>
              </div>
            </form>
          </div>

          {knowledge.feedback.length > 0 && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Recorded Feedback Overrides ({knowledge.feedback.length})</h3>
              {knowledge.feedback.map((f) => (
                <div key={f.id} style={{ borderTop: "1px solid var(--border)", paddingTop: 8, marginTop: 8 }}>
                  <strong>{f.feedback_type}</strong> on <code>{f.case_id}</code> by {f.submitted_by}
                  <div className="muted">
                    Expected: {f.expected_value} (was {f.actual_value}) — {f.notes}
                  </div>
                </div>
              ))}
            </div>
          )}

          <h3>Knowledge Entries ({knowledge.entries.length})</h3>
          <div className="grid-2">
            {knowledge.entries.map((k) => (
              <div key={k.id} className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                  <strong>{k.title}</strong>
                  <span className="badge badge-status">{k.kind}</span>
                </div>
                <div className="muted" style={{ marginBottom: 6 }}>{k.summary}</div>
                <div style={{ fontSize: 12.5 }}>{k.content}</div>
                {k.conflict_note && (
                  <div style={{ color: "#fde68a", fontSize: 12, marginTop: 6 }}>Note: {k.conflict_note}</div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 5: OBSERVABILITY & EVALS */}
      {tab === "obs" && (
        <div className="page-wrap">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 16 }}>
            <h2 style={{ margin: 0 }}>Observability, Live Runtime Settings, Sandbox & Evals</h2>
            <button className="btn btn-primary" onClick={handleRunEvals} disabled={busy}>
              <Play size={14} /> Run AI Evaluation Suite
            </button>
          </div>

          {obsSummary && (
            <div className="stat-grid">
              <div className="stat-card">
                <div className="muted">Active Provider</div>
                <div className="stat-val" style={{ fontSize: 16 }}>{obsSummary.active_provider}</div>
              </div>
              <div className="stat-card">
                <div className="muted">Total Cases</div>
                <div className="stat-val">{obsSummary.total_cases}</div>
              </div>
              <div className="stat-card">
                <div className="muted">Tool Calls</div>
                <div className="stat-val">{obsSummary.total_tool_calls}</div>
              </div>
              <div className="stat-card">
                <div className="muted">Avg Latency</div>
                <div className="stat-val">{obsSummary.avg_latency_ms}ms</div>
              </div>
              <div className="stat-card">
                <div className="muted">Total Cost</div>
                <div className="stat-val">${obsSummary.total_cost_usd}</div>
              </div>
              <div className="stat-card">
                <div className="muted">RBAC Denials</div>
                <div className="stat-val">{obsSummary.rbac_denials}</div>
              </div>
            </div>
          )}

          {/* Dynamic Runtime LLM Provider Configuration */}
          <div className="grid-2" style={{ marginBottom: 14 }}>
            <form onSubmit={handleSaveLlmSettings} className="card">
              <div className="row" style={{ marginBottom: 10 }}>
                <Settings2 size={15} color="#818cf8" />
                <h3 style={{ margin: 0 }}>Dynamic Runtime LLM Provider</h3>
              </div>
              <div style={{ display: "grid", gap: 8 }}>
                <div className="row">
                  <select
                    style={{ flex: 1 }}
                    value={llmForm.llm_provider}
                    onChange={(e) => setLlmForm((p) => ({ ...p, llm_provider: e.target.value }))}
                  >
                    <option value="auto">auto (Live key if set, else Simulated)</option>
                    <option value="simulated">simulated (Zero-key tool-driven agent)</option>
                    <option value="openai">openai (Live OpenAI / Compatible)</option>
                    <option value="gemini">gemini (Live Google Gemini)</option>
                  </select>
                  <input
                    type="number"
                    style={{ width: 95 }}
                    value={llmForm.max_agent_steps}
                    onChange={(e) => setLlmForm((p) => ({ ...p, max_agent_steps: Number(e.target.value) }))}
                    title="Max ReAct steps"
                  />
                </div>
                <div className="row">
                  <input
                    style={{ flex: 1 }}
                    placeholder="OpenAI model"
                    value={llmForm.openai_model}
                    onChange={(e) => setLlmForm((p) => ({ ...p, openai_model: e.target.value }))}
                  />
                  <input
                    style={{ flex: 1 }}
                    placeholder="Gemini model"
                    value={llmForm.gemini_model}
                    onChange={(e) => setLlmForm((p) => ({ ...p, gemini_model: e.target.value }))}
                  />
                </div>
                <div className="row">
                  <input
                    type="password"
                    style={{ flex: 1 }}
                    placeholder="Session OPENAI_API_KEY (optional)"
                    value={llmForm.openai_api_key}
                    onChange={(e) => setLlmForm((p) => ({ ...p, openai_api_key: e.target.value }))}
                  />
                  <input
                    type="password"
                    style={{ flex: 1 }}
                    placeholder="Session GEMINI_API_KEY (optional)"
                    value={llmForm.gemini_api_key}
                    onChange={(e) => setLlmForm((p) => ({ ...p, gemini_api_key: e.target.value }))}
                  />
                </div>
                <button className="btn btn-primary" type="submit" disabled={busy}>
                  Apply Live Provider Settings
                </button>
              </div>
            </form>

            {/* Interactive Sandbox Service Simulator */}
            <form onSubmit={handleSimulateSandbox} className="card">
              <h3 style={{ marginTop: 0 }}>Interactive FinCollect Sandbox Simulator</h3>
              <div style={{ display: "grid", gap: 8 }}>
                <select value={simScenario} onChange={(e) => setSimScenario(e.target.value)}>
                  <option value="dashboard">dashboard (get_collection_summary)</option>
                  <option value="dialer">dialer (can_place_call)</option>
                  <option value="whatsapp">whatsapp (dispatch_pending_reminders)</option>
                  <option value="reports">reports (export_collection_report)</option>
                </select>
                <input
                  value={simParamsText}
                  onChange={(e) => setSimParamsText(e.target.value)}
                  placeholder='{"date": "2026-12-12", "region": "West"}'
                />
                <button className="btn btn-green" type="submit" disabled={busy}>
                  <Play size={14} /> Execute Sandbox Endpoint
                </button>
                {simOutput && <pre className="codebox">{JSON.stringify(simOutput, null, 2)}</pre>}
              </div>
            </form>
          </div>

          {sandboxStatus && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Live FinCollect Sandbox Explorer (Dynamic DB, Configs & Logs)</h3>
              <div className="row" style={{ marginBottom: 10 }}>
                <span className={`badge ${sandboxStatus.all_tests_passing ? "badge-ok" : "badge-bug"}`}>
                  Sandbox Pytest: {sandboxStatus.all_tests_passing ? "ALL PASSING" : "FAILING (Intentional Baseline Bugs)"}
                </span>
                <span className="muted">{sandboxStatus.pytest_summary}</span>
              </div>
              <div className="grid-2">
                {Object.entries(sandboxStatus.configs || {}).map(([name, cfg]) => (
                  <div key={name}>
                    <strong>Config: {name}</strong>
                    <pre className="codebox">{JSON.stringify(cfg, null, 2)}</pre>
                  </div>
                ))}
              </div>
              <details style={{ marginTop: 8 }}>
                <summary className="muted" style={{ cursor: "pointer" }}>
                  Inspect Live SQLite Tables ({Object.keys(sandboxStatus.tables || {}).join(", ")})
                </summary>
                <pre className="codebox">{JSON.stringify(sandboxStatus.tables, null, 2)}</pre>
              </details>
            </div>
          )}

          {/* Custom Unseen Eval Case Injector */}
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Add Unseen Case to AI Evaluation Run (Optional)</h3>
            <div className="row">
              <input
                style={{ flex: 2 }}
                placeholder="Unseen user problem statement to score dynamically..."
                value={customEvalPrompt}
                onChange={(e) => setCustomEvalPrompt(e.target.value)}
              />
              <select value={customEvalCls} onChange={(e) => setCustomEvalCls(e.target.value)}>
                <option value="bug">expected: bug</option>
                <option value="new_feature">expected: new_feature</option>
                <option value="enhancement">expected: enhancement</option>
                <option value="config_or_ops">expected: config_or_ops</option>
              </select>
              <select value={customEvalStatus} onChange={(e) => setCustomEvalStatus(e.target.value)}>
                <option value="awaiting_info">expected: awaiting_info</option>
                <option value="escalated">expected: escalated</option>
                <option value="pr_ready">expected: pr_ready</option>
                <option value="awaiting_approval">expected: awaiting_approval</option>
              </select>
              <button className="btn btn-primary" onClick={handleRunEvals} disabled={busy}>
                <Play size={14} /> Run Eval
              </button>
            </div>
          </div>

          <h3>AI Evaluation Runs ({evalRuns.length})</h3>
          {evalRuns.map((run) => (
            <div key={run.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <strong>{run.id} ({run.provider_mode})</strong>
                <span className="badge badge-ok">
                  Passed: {run.passed_cases}/{run.total_cases} · Avg Score: {run.avg_score} · Avg Latency: {run.avg_latency_ms}ms
                </span>
              </div>
              {run.results.map((r) => (
                <div key={r.test_id} style={{ borderTop: "1px solid var(--border)", paddingTop: 7, marginTop: 7 }}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <strong>{r.test_id}: {r.name}</strong>
                    <span className={`badge ${r.passed ? "badge-ok" : "badge-bug"}`}>
                      {r.passed ? "PASS" : "FAIL"} ({r.score})
                    </span>
                  </div>
                  <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>{r.checks.join(" | ")}</div>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
