import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  GitPullRequest,
  Play,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiRequest } from "./api";

const DEMO_SCENARIOS = [
  {
    id: "S1",
    label: "S1: Ambiguous Bug (Dashboard)",
    title: "Collection dashboard numbers mismatch",
    description: "The collection dashboard is showing incorrect numbers.",
  },
  {
    id: "S2",
    label: "S2: Ambiguous Req (AI Productivity)",
    title: "Improve agent productivity with AI",
    description: "We need AI to improve agent productivity.",
  },
  {
    id: "S3",
    label: "S3: Wrong Initial Class (7 PM Dialer)",
    title: "Agents blocked from calling after 7 PM",
    description: "The system is not allowing agents to call customers after 7 PM. Please fix this.",
  },
  {
    id: "S4",
    label: "S4: Feature Req (CSV Export -> Conflict)",
    title: "CSV collection report download with phone numbers",
    description: "We need an option to download collection reports as CSV including unmasked customer phone numbers for Ops callback teams.",
  },
  {
    id: "S5",
    label: "S5: Failed Auto-Fix (WhatsApp 429)",
    title: "WhatsApp reminders failing / duplicating on retry",
    description: "Customers are not receiving WhatsApp payment reminders reliably and some get duplicates during retries.",
  },
];

export default function App() {
  const [tab, setTab] = useState("cases");
  const [users, setUsers] = useState([]);
  const [userId, setUserId] = useState("user-ops-1");
  const [cases, setCases] = useState([]);
  const [selectedCaseId, setSelectedCaseId] = useState(null);
  const [caseDetail, setCaseDetail] = useState(null);

  const [newDesc, setNewDesc] = useState("");
  const [replyText, setReplyText] = useState("");
  const [asStakeholder, setAsStakeholder] = useState(false);
  const [stakeholderName, setStakeholderName] = useState("Compliance Lead (Arjun)");

  const [prds, setPrds] = useState([]);
  const [prs, setPrs] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [knowledge, setKnowledge] = useState({ entries: [], feedback: [] });
  const [obsSummary, setObsSummary] = useState(null);
  const [sandboxStatus, setSandboxStatus] = useState(null);
  const [evalRuns, setEvalRuns] = useState([]);

  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState(null);

  const [fbCaseId, setFbCaseId] = useState("");
  const [fbType, setFbType] = useState("classification_override");
  const [fbExpected, setFbExpected] = useState("");
  const [fbNotes, setFbNotes] = useState("");

  const activeUser = users.find((u) => u.id === userId);

  function notify(type, text) {
    setBanner({ type, text });
    setTimeout(() => setBanner(null), 6000);
  }

  async function refreshAll(targetCaseId = selectedCaseId) {
    try {
      const [uList, cList] = await Promise.all([
        apiRequest("/api/users", { userId }),
        apiRequest("/api/cases", { userId }),
      ]);
      setUsers(uList);
      setCases(cList);
      const cid = targetCaseId || (cList[0] ? cList[0].id : null);
      if (cid) {
        setSelectedCaseId(cid);
        const detail = await apiRequest(`/api/cases/${cid}`, { userId });
        setCaseDetail(detail);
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
        const [s, sb, ev] = await Promise.all([
          apiRequest("/api/observability/summary", { userId }),
          apiRequest("/api/sandbox/status", { userId }),
          apiRequest("/api/evals", { userId }),
        ]);
        setObsSummary(s);
        setSandboxStatus(sb);
        setEvalRuns(ev);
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

  async function handleCreateCase(desc, title = null) {
    if (!desc.trim()) return;
    setBusy(true);
    try {
      const detail = await apiRequest("/api/cases", {
        method: "POST",
        userId,
        body: { title, description: desc },
      });
      setNewDesc("");
      setTab("cases");
      await refreshAll(detail.case.id);
      notify("ok", `Case ${detail.case.id} created (${detail.case.classification})`);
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
    const notes =
      choice === "A"
        ? "Approved Position A with role-gated audit logging."
        : choice === "B"
        ? "Approved Position B: strictly mask PII in CSV exports."
        : "Compromise: mask phone by default; allow unmasked export only for admin role.";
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

  async function handleRunEvals() {
    setBusy(true);
    try {
      const res = await apiRequest("/api/evals/run", { method: "POST", userId });
      await loadTabData("obs");
      notify("ok", `Eval Run ${res.id}: ${res.passed_cases}/${res.total_cases} passed (avg ${res.avg_score})`);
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
      notify("ok", "FinCollect sandbox reset to baseline state.");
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

  return (
    <div>
      {/* Top Navigation & RBAC Switcher */}
      <header className="topbar">
        <div className="brand">
          <Bot size={20} color="#4f8cff" />
          <span>Resolvr</span>
          <span className="brand-badge">Autonomous Product & Eng Agent</span>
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
          <ShieldCheck size={15} color="#93a4bf" />
          <select value={userId} onChange={(e) => setUserId(e.target.value)} title="Active RBAC Persona">
            {users.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name} ({u.role})
              </option>
            ))}
          </select>
          <button className="btn" onClick={handleResetSandbox} disabled={busy} title="Reset FinCollect Sandbox">
            <RotateCcw size={14} /> Reset Sandbox
          </button>
        </div>
      </header>

      {/* Mandatory Scenarios Quick Launcher */}
      <div className="demo-strip">
        <span className="demo-label">Mandatory Demos:</span>
        {DEMO_SCENARIOS.map((s) => (
          <button
            key={s.id}
            className="chip-btn"
            disabled={busy}
            onClick={() => handleCreateCase(s.description, s.title)}
          >
            + {s.label}
          </button>
        ))}
      </div>

      {banner && (
        <div className={`alert-banner ${banner.type === "err" ? "alert-err" : "alert-ok"}`}>
          <span>{banner.text}</span>
          <button className="btn" onClick={() => setBanner(null)}>Dismiss</button>
        </div>
      )}

      {/* TAB 1: CASES & AGENT */}
      {tab === "cases" && (
        <div className="workspace-grid">
          {/* Left: New Request & Case Queue */}
          <div className="pane">
            <div className="card">
              <div style={{ fontWeight: 600, marginBottom: 8 }}>Raise New Problem / Request</div>
              <textarea
                rows={3}
                style={{ width: "100%", marginBottom: 8 }}
                placeholder="Describe any bug, ops issue, or product idea in natural language..."
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
              <button
                className="btn btn-primary"
                style={{ width: "100%", justifyContent: "center" }}
                disabled={busy || !newDesc.trim()}
                onClick={() => handleCreateCase(newDesc)}
              >
                <Send size={14} /> Submit to Resolvr AI
              </button>
            </div>

            <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
              <span className="muted" style={{ fontWeight: 600 }}>Cases ({cases.length})</span>
              <button className="btn" onClick={() => refreshAll()}><RefreshCw size={12} /></button>
            </div>

            {cases.map((c) => (
              <div
                key={c.id}
                className={`case-item ${selectedCaseId === c.id ? "selected" : ""}`}
                onClick={() => selectCase(c.id)}
              >
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                  <strong style={{ fontSize: 12 }}>{c.id}</strong>
                  <span className={`badge badge-${c.classification}`}>{c.classification}</span>
                </div>
                <div style={{ fontWeight: 500, marginBottom: 4 }}>{c.title}</div>
                <div className="row" style={{ justifyContent: "space-between", fontSize: 11.5 }}>
                  <span className="badge badge-status">{c.status}</span>
                  <span className="muted">{c.total_latency_ms}ms | ${c.total_cost_usd}</span>
                </div>
              </div>
            ))}
          </div>

          {/* Center: Conversation & Lifecycle Controls */}
          <div className="pane" style={{ display: "flex", flexDirection: "column" }}>
            {!caseDetail ? (
              <div className="muted" style={{ margin: "auto", textAlign: "center" }}>
                Select a case or launch one of the 5 Mandatory Scenarios above.
              </div>
            ) : (
              <>
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <div>
                      <h3 style={{ margin: 0 }}>{caseDetail.case.title}</h3>
                      <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                        {caseDetail.case.id} · Confidence: {Math.round(caseDetail.case.classification_confidence * 100)}% ·
                        Reopens: {caseDetail.case.reopen_count}
                      </div>
                    </div>
                    <div className="row">
                      <button className="btn" onClick={handleFollowup} disabled={busy}>Follow-Up</button>
                      <button className="btn btn-green" onClick={() => handleValidate(true)} disabled={busy}>
                        Validate Resolved
                      </button>
                      <button className="btn btn-amber" onClick={() => handleValidate(false)} disabled={busy}>
                        Reopen
                      </button>
                    </div>
                  </div>
                  {caseDetail.case.blocker_reason && (
                    <div style={{ marginTop: 8, color: "#fcd34d", fontSize: 12 }}>
                      <AlertTriangle size={13} style={{ verticalAlign: "middle" }} /> Blocker: {caseDetail.case.blocker_reason}
                    </div>
                  )}
                </div>

                <div style={{ flex: 1, overflowY: "auto", marginBottom: 12 }}>
                  {caseDetail.messages.map((m) => (
                    <div key={m.id} className={`msg-bubble msg-${m.sender_type}`}>
                      <div className="msg-header">
                        <span>
                          <strong>{m.sender_name}</strong> ({m.sender_role})
                        </span>
                        <span>
                          {m.metadata?.provider_mode && `${m.metadata.provider_mode} · `}
                          {m.metadata?.tools_called?.length > 0 && `tools: ${m.metadata.tools_called.join(", ")}`}
                        </span>
                      </div>
                      <div className="msg-body">{m.content}</div>
                    </div>
                  ))}
                </div>

                <form onSubmit={handleSendMessage} className="card" style={{ marginBottom: 0 }}>
                  <div className="row" style={{ marginBottom: 8, justifyContent: "space-between" }}>
                    <label className="row" style={{ fontSize: 12, cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        checked={asStakeholder}
                        onChange={(e) => setAsStakeholder(e.target.checked)}
                      />
                      Reply as Second Stakeholder (for Scenario 4 Conflict Test)
                    </label>
                    {asStakeholder && (
                      <input
                        style={{ width: 220 }}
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
                          ? "e.g., Compliance forbids exporting unmasked phone numbers; mask PII in all CSV downloads."
                          : "Answer the AI's questions or provide new context..."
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
            {caseDetail && (
              <>
                <div className="card">
                  <div className="row" style={{ marginBottom: 6 }}>
                    <Cpu size={14} color="#4f8cff" />
                    <strong>Classification & Revisions</strong>
                  </div>
                  <div style={{ fontSize: 12, marginBottom: 6 }}>{caseDetail.case.classification_reason}</div>
                  {caseDetail.classification_events.map((ev) => (
                    <div key={ev.id} style={{ fontSize: 11.5, borderTop: "1px solid var(--border)", paddingTop: 6, marginTop: 6 }}>
                      <code>{ev.previous_classification}</code> → <code>{ev.new_classification}</code> ({Math.round(ev.confidence * 100)}%)
                      <div className="muted">{ev.reason}</div>
                    </div>
                  ))}
                </div>

                <div className="card">
                  <strong>Belief State & Memory</strong>
                  <pre className="codebox">{JSON.stringify(caseDetail.belief_state, null, 2)}</pre>
                </div>

                {caseDetail.pull_requests.length > 0 && (
                  <div className="card">
                    <strong>Linked Pull Requests</strong>
                    {caseDetail.pull_requests.map((pr) => (
                      <div key={pr.id} style={{ marginTop: 6, fontSize: 12 }}>
                        <strong>{pr.id}</strong> — <span className="badge badge-status">{pr.status}</span>
                        <div className="muted">Tests passed: {String(pr.test_passed)}</div>
                      </div>
                    ))}
                  </div>
                )}

                {caseDetail.follow_ups.length > 0 && (
                  <div className="card">
                    <strong>Tracked Follow-Ups</strong>
                    {caseDetail.follow_ups.map((f) => (
                      <div key={f.id} style={{ marginTop: 6, fontSize: 12, borderTop: "1px solid var(--border)", paddingTop: 6 }}>
                        <div><strong>{f.id}</strong> → {f.target_user} ({f.status})</div>
                        <div className="muted">{f.message}</div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="card">
                  <strong>Tool Calls & Audit Trail ({caseDetail.audit_logs.length})</strong>
                  {caseDetail.audit_logs.slice(0, 15).map((l) => (
                    <div key={l.id} style={{ fontSize: 11.5, borderTop: "1px solid var(--border)", paddingTop: 6, marginTop: 6 }}>
                      <div className="row" style={{ justifyContent: "space-between" }}>
                        <strong>{l.tool_name || l.action}</strong>
                        <span className={l.status === "error" || l.status === "denied" ? "badge badge-bug" : "badge badge-ok"}>
                          {l.status} ({l.latency_ms}ms)
                        </span>
                      </div>
                      <div className="muted">{l.output_summary.slice(0, 160)}</div>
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
          <h2>Product Requirement Documents & Conflict Resolution</h2>
          {prds.length === 0 && <div className="muted">No PRDs created yet. Try Scenario 2 or Scenario 4.</div>}
          {prds.map((prd) => (
            <div key={prd.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                <div>
                  <h3 style={{ margin: 0 }}>{prd.title} ({prd.id})</h3>
                  <div className="muted">
                    Case: {prd.case_id} · Current Version: v{prd.current_version} · Status: <strong>{prd.status}</strong>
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

              {prd.conflicts.filter((c) => c.status === "open").map((c) => (
                <div key={c.id} className="card" style={{ borderColor: "#f59e0b", background: "#1e1710" }}>
                  <div style={{ fontWeight: 700, color: "#fcd34d", marginBottom: 8 }}>
                    <AlertTriangle size={14} style={{ verticalAlign: "middle" }} /> Open Stakeholder Conflict ({c.id}) — Field: <code>{c.field_path}</code>
                  </div>
                  <div className="grid-2" style={{ marginBottom: 10 }}>
                    <div className="card">
                      <strong>Position A ({c.stakeholder_a})</strong>
                      <p>{c.position_a}</p>
                    </div>
                    <div className="card">
                      <strong>Position B ({c.stakeholder_b})</strong>
                      <p>{c.position_b}</p>
                    </div>
                  </div>
                  <div className="row">
                    <button className="btn btn-primary" disabled={busy} onClick={() => handleResolveConflict(c.id, "A")}>Choose Position A</button>
                    <button className="btn btn-primary" disabled={busy} onClick={() => handleResolveConflict(c.id, "B")}>Choose Position B</button>
                    <button className="btn btn-amber" disabled={busy} onClick={() => handleResolveConflict(c.id, "custom")}>Resolve with RBAC Compromise</button>
                  </div>
                </div>
              ))}

              {prd.versions.map((v) => (
                <div key={v.version} style={{ marginTop: 10 }}>
                  <div className="muted" style={{ fontWeight: 600 }}>
                    Version {v.version} ({v.author_type}) — {v.change_summary}
                  </div>
                  <pre className="codebox">{JSON.stringify(v.content, null, 2)}</pre>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: PRs & TICKETS */}
      {tab === "eng" && (
        <div className="page-wrap">
          <h2>Autonomous Pull Requests & Engineering Tickets</h2>
          <h3>Pull Requests ({prs.length})</h3>
          {prs.map((pr) => (
            <div key={pr.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                <div>
                  <strong>{pr.id}</strong> · <code>{pr.branch_name}</code> → <code>{pr.target_file}</code>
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
              <pre className="codebox">{pr.diff_text}</pre>
              <details>
                <summary className="muted" style={{ cursor: "pointer" }}>View pytest output ({pr.test_command})</summary>
                <pre className="codebox">{pr.test_output}</pre>
              </details>
            </div>
          ))}

          <h3>Tickets & Escalations ({tickets.length})</h3>
          {tickets.map((t) => (
            <div key={t.id} className="card">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <strong>{t.id} · {t.title}</strong>
                <div className="row">
                  <span className="badge badge-status">{t.ticket_type}</span>
                  <span className="badge badge-config_or_ops">{t.priority}</span>
                  <span className="badge badge-ok">{t.status}</span>
                </div>
              </div>
              <div className="muted" style={{ marginTop: 4 }}>Case: {t.case_id} · Assignee: {t.assignee_role}</div>
              <pre className="codebox">{t.description}</pre>
            </div>
          ))}
        </div>
      )}

      {/* TAB 4: KNOWLEDGE & FEEDBACK */}
      {tab === "kb" && (
        <div className="page-wrap">
          <h2>Knowledge Base & Continuous Learning Loop</h2>
          <div className="grid-2">
            <form onSubmit={handleFeedbackSubmit} className="card">
              <h3 style={{ marginTop: 0 }}>Submit Human Feedback / AI Override</h3>
              <div style={{ display: "grid", gap: 8 }}>
                <select value={fbCaseId || selectedCaseId || ""} onChange={(e) => setFbCaseId(e.target.value)}>
                  <option value="">Select Case...</option>
                  {cases.map((c) => <option key={c.id} value={c.id}>{c.id}: {c.title}</option>)}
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
                  placeholder="Reasoning / business rule for future learning..."
                  value={fbNotes}
                  onChange={(e) => setFbNotes(e.target.value)}
                />
                <button className="btn btn-primary" type="submit" disabled={busy}>Record Feedback to KB</button>
              </div>
            </form>

            <div className="card">
              <h3 style={{ marginTop: 0 }}>Recorded Feedback ({knowledge.feedback.length})</h3>
              {knowledge.feedback.map((f) => (
                <div key={f.id} style={{ borderTop: "1px solid var(--border)", paddingTop: 8, marginTop: 8 }}>
                  <strong>{f.feedback_type}</strong> on {f.case_id} by {f.submitted_by}
                  <div className="muted">Expected: {f.expected_value} (was {f.actual_value}) — {f.notes}</div>
                </div>
              ))}
            </div>
          </div>

          <h3>Knowledge Entries ({knowledge.entries.length})</h3>
          <div className="grid-2">
            {knowledge.entries.map((k) => (
              <div key={k.id} className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                  <strong>{k.title}</strong>
                  <span className="badge badge-status">{k.kind}</span>
                </div>
                <div className="muted" style={{ marginBottom: 6 }}>{k.summary}</div>
                <div style={{ fontSize: 12 }}>{k.content}</div>
                {k.conflict_note && <div style={{ color: "#fcd34d", fontSize: 12, marginTop: 6 }}>Note: {k.conflict_note}</div>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 5: OBSERVABILITY & EVALS */}
      {tab === "obs" && (
        <div className="page-wrap">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 14 }}>
            <h2 style={{ margin: 0 }}>Observability, FinCollect Sandbox & AI Evaluation</h2>
            <button className="btn btn-primary" onClick={handleRunEvals} disabled={busy}>
              <Play size={14} /> Run AI Evaluation Suite
            </button>
          </div>

          {obsSummary && (
            <div className="stat-grid">
              <div className="stat-card"><div className="muted">Provider Mode</div><div className="stat-val" style={{ fontSize: 15 }}>{obsSummary.active_provider}</div></div>
              <div className="stat-card"><div className="muted">Total Cases</div><div className="stat-val">{obsSummary.total_cases}</div></div>
              <div className="stat-card"><div className="muted">Tool Calls</div><div className="stat-val">{obsSummary.total_tool_calls}</div></div>
              <div className="stat-card"><div className="muted">Avg Latency</div><div className="stat-val">{obsSummary.avg_latency_ms}ms</div></div>
              <div className="stat-card"><div className="muted">Total Cost</div><div className="stat-val">${obsSummary.total_cost_usd}</div></div>
              <div className="stat-card"><div className="muted">RBAC Denials</div><div className="stat-val">{obsSummary.rbac_denials}</div></div>
            </div>
          )}

          {sandboxStatus && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Live FinCollect Sandbox State</h3>
              <div className="row" style={{ marginBottom: 8 }}>
                <span className={`badge ${sandboxStatus.all_tests_passing ? "badge-ok" : "badge-bug"}`}>
                  Sandbox Pytest: {sandboxStatus.all_tests_passing ? "ALL PASSING" : "FAILING (Intentional Baseline Bugs)"}
                </span>
                <span className="muted">{sandboxStatus.pytest_summary}</span>
              </div>
              <div className="grid-2">
                <div>
                  <strong>Dashboard Summary (2026-12-12, West)</strong>
                  <pre className="codebox">{JSON.stringify(sandboxStatus.dashboard_sample_west, null, 2)}</pre>
                </div>
                <div>
                  <strong>Calling Policy (calling_policy.json)</strong>
                  <pre className="codebox">{JSON.stringify(sandboxStatus.calling_policy, null, 2)}</pre>
                </div>
              </div>
            </div>
          )}

          <h3>AI Evaluation Runs ({evalRuns.length})</h3>
          {evalRuns.map((run) => (
            <div key={run.id} className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                <strong>{run.id} ({run.provider_mode})</strong>
                <span className="badge badge-ok">
                  Passed: {run.passed_cases}/{run.total_cases} · Avg Score: {run.avg_score} · Avg Latency: {run.avg_latency_ms}ms
                </span>
              </div>
              {run.results.map((r) => (
                <div key={r.test_id} style={{ borderTop: "1px solid var(--border)", paddingTop: 6, marginTop: 6 }}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <strong>{r.test_id}: {r.name}</strong>
                    <span className={`badge ${r.passed ? "badge-ok" : "badge-bug"}`}>
                      {r.passed ? "PASS" : "FAIL"} ({r.score})
                    </span>
                  </div>
                  <div className="muted" style={{ fontSize: 12 }}>{r.checks.join(" | ")}</div>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
