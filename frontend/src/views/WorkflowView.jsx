import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  Loader2,
  Mail,
  RotateCcw,
  Send,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import StatusBadge from "../components/StatusBadge";
import { submitApprovalDecision } from "../lib/api";
import {
  WORKFLOW_STEP_DEFS,
  formatCoords,
  formatTimestamp,
} from "../lib/format";

function StepIcon({ status }) {
  if (status === "completed") {
    return <CheckCircle2 className="h-5 w-5 text-emerald-400" />;
  }
  if (status === "running") {
    return <Loader2 className="h-5 w-5 animate-spin text-cyan-300" />;
  }
  if (status === "awaiting_approval") {
    return <ShieldCheck className="h-5 w-5 text-amber-300 animate-pulse" />;
  }
  if (status === "revision") {
    return <RotateCcw className="h-5 w-5 text-blue-300" />;
  }
  if (status === "error") {
    return <AlertTriangle className="h-5 w-5 text-rose-400" />;
  }
  if (status === "rejected") {
    return <XCircle className="h-5 w-5 text-slate-400" />;
  }
  return <Clock className="h-5 w-5 text-slate-600" />;
}

export default function WorkflowView({
  reports,
  activeReportId,
  onSelectReport,
  onNavigate,
}) {
  const [feedback, setFeedback] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [decisionError, setDecisionError] = useState("");

  const selected =
    reports.find((r) => r.thread_id === activeReportId) || reports[0] || null;

  const handleDecision = async (approved, customFeedback = "") => {
    if (!selected) return;
    setDecisionError("");
    setSubmitting(true);
    try {
      await submitApprovalDecision(selected.thread_id, {
        approved,
        feedback: customFeedback,
      });
      setFeedback("");
    } catch (err) {
      setDecisionError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (!selected) {
    return (
      <div className="glass-panel flex flex-col items-center justify-center rounded-2xl py-20 text-center animate-fade-up">
        <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-cyan-500/20 bg-navy-850 text-cyan-300">
          <Activity className="h-7 w-7" />
        </div>
        <h2 className="mt-4 text-base font-semibold text-white">
          No workflow runs yet
        </h2>
        <p className="mt-1.5 max-w-md text-xs text-slate-400">
          Trigger a report from Live Detection (camera or reference video) or from Detection History to inspect every LangGraph agent step in real time.
        </p>
        <button
          type="button"
          onClick={() => onNavigate("detect")}
          className="mt-5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:brightness-110"
        >
          Go to Live Detection
        </button>
      </div>
    );
  }

  const state = selected.state || {};
  const stages = selected.stages || {};
  const interruptPayload = selected.interrupt_payload;

  const formattedLocation =
    typeof state.location_details === "object" && state.location_details !== null
      ? state.location_details.formatted_address || JSON.stringify(state.location_details)
      : state.location_details || "—";

  return (
    <div className="grid gap-6 xl:grid-cols-3 animate-fade-up">
      {/* Left: Report Runs List */}
      <div className="glass-panel rounded-2xl p-4">
        <h2 className="mb-3 px-1 text-sm font-semibold text-white">
          Workflow Runs ({reports.length})
        </h2>
        <div className="max-h-[680px] space-y-2 overflow-y-auto pr-1">
          {reports.map((rep) => {
            const active = rep.thread_id === selected.thread_id;
            return (
              <button
                key={rep.thread_id}
                type="button"
                onClick={() => onSelectReport(rep.thread_id)}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  active
                    ? "border-cyan-400/40 bg-cyan-500/12"
                    : "border-slate-800/80 bg-navy-900/60 hover:border-cyan-500/25"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-xs font-semibold text-white">
                    {rep.thread_id}
                  </span>
                  <StatusBadge
                    status={rep.status}
                    pulse={
                      rep.status === "running" ||
                      rep.status === "awaiting_approval"
                    }
                  />
                </div>
                <p className="mt-1.5 truncate text-[11px] text-slate-300">
                  {rep.state?.authority_name ||
                    (rep.source_type === "reference_video"
                      ? "Reference Video Run"
                      : "Live Pothole Snapshot")}
                </p>
                <p className="mt-1 font-mono text-[10px] text-slate-500">
                  {formatTimestamp(rep.updated_at || rep.created_at)}
                </p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right: Pipeline Timeline + Actual Backend Output + HITL Approval */}
      <div className="space-y-6 xl:col-span-2">
        {/* Run Header */}
        <div className="glass-panel rounded-2xl p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="font-mono text-base font-bold text-white">
                  {selected.thread_id}
                </h2>
                <StatusBadge
                  status={selected.status}
                  pulse={
                    selected.status === "running" ||
                    selected.status === "awaiting_approval"
                  }
                />
              </div>
              <p className="mt-1 font-mono text-xs text-slate-400">
                {formatCoords(selected.latitude, selected.longitude, 6)} · Started{" "}
                {formatTimestamp(selected.created_at)}
              </p>
            </div>
            {state.email_message_id && (
              <span className="rounded-lg border border-emerald-400/30 bg-emerald-500/12 px-3 py-1.5 font-mono text-[11px] text-emerald-200">
                Gmail ID: {state.email_message_id}
              </span>
            )}
          </div>

          {selected.error && (
            <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-rose-400/35 bg-rose-500/10 p-3.5 text-xs text-rose-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" />
              <div>
                <p className="font-semibold">
                  Stopped at {selected.error_node || "workflow"}
                </p>
                <p className="mt-0.5 text-rose-200/90">{selected.error}</p>
              </div>
            </div>
          )}
        </div>

        {/* Human Approval Interrupt Panel */}
        {selected.status === "awaiting_approval" && interruptPayload && (
          <div className="glass-panel rounded-2xl border-amber-400/40 bg-gradient-to-br from-amber-500/10 via-navy-850/95 to-navy-900 p-5 shadow-lg shadow-amber-500/10">
            <div className="flex items-center gap-2.5 text-amber-300">
              <ShieldCheck className="h-5 w-5" />
              <h3 className="text-sm font-bold text-white">
                Human Approval Required (LangGraph Interrupt)
              </h3>
            </div>
            <p className="mt-1 text-xs text-slate-300">
              {interruptPayload.message ||
                "Review the generated pothole report before dispatching via Gmail MCP."}
            </p>

            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <div className="space-y-2 rounded-xl border border-cyan-500/15 bg-navy-900/80 p-3.5 text-xs">
                <div>
                  <span className="text-slate-400">Authority: </span>
                  <span className="font-semibold text-white">
                    {interruptPayload.authority_name || "—"}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400">Recipient: </span>
                  <span className="font-mono text-cyan-300">
                    {interruptPayload.authority_email || "—"}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400">Location: </span>
                  <span className="text-slate-200">{formattedLocation}</span>
                </div>
              </div>

              {(interruptPayload.annotated_image_url ||
                selected.annotated_image_url) && (
                <img
                  src={
                    interruptPayload.annotated_image_url ||
                    selected.annotated_image_url
                  }
                  alt="Annotated pothole evidence"
                  className="h-32 w-full rounded-xl border border-cyan-500/20 object-cover"
                />
              )}
            </div>

            <div className="mt-4 rounded-xl border border-cyan-500/15 bg-navy-950/80 p-4">
              <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                Subject
              </p>
              <p className="mt-1 text-sm font-semibold text-white">
                {interruptPayload.email_subject || "—"}
              </p>
              <p className="mt-3 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                Email Body
              </p>
              <pre className="mt-1 max-h-56 overflow-y-auto whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-200">
                {interruptPayload.email_body || "—"}
              </pre>
            </div>

            <div className="mt-4">
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Optional Revision Feedback (for AI Mail Agent)
              </label>
              <textarea
                rows={2}
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                placeholder="e.g., Remove markdown formatting, make it concise, emphasize pedestrian safety..."
                className="w-full rounded-xl border border-cyan-500/20 bg-navy-900/80 p-3 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-cyan-400/50"
              />
            </div>

            {decisionError && (
              <p className="mt-2 text-xs text-rose-300">{decisionError}</p>
            )}

            <div className="mt-4 flex flex-wrap gap-2.5">
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDecision(true, "")}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                {submitting ? "Processing..." : "Approve & Send Email"}
              </button>

              <button
                type="button"
                disabled={submitting || !feedback.trim()}
                onClick={() => handleDecision(false, feedback.trim())}
                className="inline-flex items-center gap-2 rounded-xl border border-blue-400/35 bg-blue-500/15 px-4 py-2.5 text-xs font-semibold text-blue-200 transition hover:bg-blue-500/25 disabled:opacity-40"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Request AI Revision
              </button>

              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDecision(false, "")}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-navy-850 px-4 py-2.5 text-xs font-medium text-slate-300 transition hover:border-rose-400/35 hover:text-rose-200 disabled:opacity-50"
              >
                <XCircle className="h-3.5 w-3.5" />
                Cancel Report
              </button>
            </div>
          </div>
        )}

        {/* Step-by-Step LangGraph Pipeline */}
        <div className="glass-panel rounded-2xl p-5">
          <h3 className="mb-4 text-sm font-semibold text-white">
            Multi-Agent Execution Pipeline
          </h3>
          <div className="space-y-3">
            {WORKFLOW_STEP_DEFS.map((def, idx) => {
              const info = stages[def.key] || { status: "pending" };
              const status = info.status;
              return (
                <div
                  key={def.key}
                  className={`flex items-start gap-3.5 rounded-xl border p-3.5 transition ${
                    status === "awaiting_approval"
                      ? "border-amber-400/35 bg-amber-500/8"
                      : status === "completed"
                      ? "border-emerald-400/20 bg-emerald-500/6"
                      : status === "error"
                      ? "border-rose-400/30 bg-rose-500/8"
                      : status === "running"
                      ? "border-cyan-400/35 bg-cyan-500/10"
                      : "border-slate-800/80 bg-navy-900/50"
                  }`}
                >
                  <div className="mt-0.5 shrink-0">
                    <StepIcon status={status} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-white">
                        {idx + 1}. {def.title}
                      </p>
                      <span className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
                        {status.replace("_", " ")}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400">{def.subtitle}</p>
                    {info.summary && (
                      <p className="mt-1.5 rounded-lg bg-navy-950/60 px-2.5 py-1.5 font-mono text-[11px] text-cyan-200">
                        {info.summary}
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Actual Backend Details Card */}
        {(state.authority_name || state.email_subject || selected.annotated_image_url) && (
          <div className="glass-panel grid gap-4 rounded-2xl p-5 md:grid-cols-2">
            <div className="space-y-2.5 text-xs">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                <Mail className="h-4 w-4 text-cyan-300" />
                Backend State Summary
              </h3>
              <div>
                <span className="text-slate-400">Location: </span>
                <span className="text-slate-200">{formattedLocation}</span>
              </div>
              <div>
                <span className="text-slate-400">Authority: </span>
                <span className="text-white">{state.authority_name || "—"}</span>
              </div>
              <div>
                <span className="text-slate-400">Responsibility: </span>
                <span className="text-slate-300">{state.authority_type || "—"}</span>
              </div>
              <div>
                <span className="text-slate-400">Verified Email: </span>
                <span className="font-mono text-cyan-300">
                  {state.verified_email || state.authority_email || "—"}
                </span>
              </div>
              {state.verification_source && (
                <div>
                  <span className="text-slate-400">Verification: </span>
                  <span className="font-mono text-emerald-300">
                    {state.verification_source}
                  </span>
                </div>
              )}
              {state.authority_source && (
                <a
                  href={state.authority_source}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-cyan-300 hover:text-cyan-200"
                >
                  Source Reference
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>

            {selected.annotated_image_url && (
              <div>
                <p className="mb-2 text-xs font-medium text-slate-400">
                  Annotated YOLO Evidence
                </p>
                <img
                  src={selected.annotated_image_url}
                  alt="Workflow annotated evidence"
                  className="h-44 w-full rounded-xl border border-cyan-500/20 object-cover"
                />
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
