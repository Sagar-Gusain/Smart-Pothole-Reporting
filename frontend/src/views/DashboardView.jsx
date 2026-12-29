import {
  AlertTriangle,
  ArrowRight,
  Camera,
  CheckCircle2,
  Clock,
  FileText,
  MailCheck,
  MapPin,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import GpsMap from "../components/GpsMap";
import {
  formatCoords,
  formatPercent,
  formatRelativeTime,
  formatTimestamp,
} from "../lib/format";

export default function DashboardView({
  metrics,
  detections,
  reports,
  activity,
  coords,
  health,
  onNavigate,
  onOpenReport,
}) {
  const pendingReports = reports.filter((r) => r.status === "awaiting_approval");

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Action banner if approvals are waiting */}
      {pendingReports.length > 0 && (
        <div className="glass-panel flex flex-col items-start justify-between gap-4 rounded-2xl border-amber-400/35 bg-gradient-to-r from-amber-500/12 via-navy-850/90 to-navy-900/90 p-5 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3.5">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-amber-400/35 bg-amber-500/15 text-amber-300">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <p className="font-display text-sm font-semibold text-white">
                {pendingReports.length} report{pendingReports.length > 1 ? "s" : ""}{" "}
                awaiting human approval
              </p>
              <p className="mt-0.5 text-xs text-slate-300">
                The LangGraph workflow is paused at the approval interrupt. Review recipient, evidence & AI email draft before Gmail MCP submission.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onOpenReport(pendingReports[0].thread_id)}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-amber-400 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-amber-300"
          >
            Review Draft
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* KPI Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total Potholes Detected"
          value={metrics.total_potholes_detected}
          sublabel={`${metrics.detection_events} recorded event${metrics.detection_events === 1 ? "" : "s"}`}
          icon={AlertTriangle}
          accent="cyan"
          onClick={() => onNavigate("history")}
        />
        <StatCard
          label="Reports Generated"
          value={metrics.reports_generated}
          sublabel="Drafted by Groq Mail Agent"
          icon={FileText}
          accent="blue"
          onClick={() => onNavigate("workflow")}
        />
        <StatCard
          label="Pending Approvals"
          value={metrics.pending_approvals}
          sublabel="Paused at LangGraph interrupt"
          icon={Clock}
          accent="amber"
          onClick={() => onNavigate("workflow")}
        />
        <StatCard
          label="Submitted Reports"
          value={metrics.submitted_reports}
          sublabel="Dispatched via Gmail MCP"
          icon={MailCheck}
          accent="emerald"
          onClick={() => onNavigate("workflow")}
        />
      </div>

      {/* Main grid: Map + Quick Actions / Activity */}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-white">
                Geospatial Detection Map
              </h2>
              <p className="text-xs text-slate-400">
                {coords
                  ? `Live GPS: ${formatCoords(coords.latitude, coords.longitude, 5)} (±${Math.round(coords.accuracy || 0)} m)`
                  : "Start GPS tracking or live detection to pin coordinates"}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("map")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/25 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-200 transition hover:bg-cyan-500/20"
            >
              <MapPin className="h-3.5 w-3.5" />
              Full Map
            </button>
          </div>
          <GpsMap coords={coords} detections={detections} height="310px" />
        </div>

        {/* Right rail: Quick Launch & System Services */}
        <div className="flex flex-col gap-6">
          <div className="glass-panel rounded-2xl p-5">
            <h2 className="text-sm font-semibold text-white">Quick Actions</h2>
            <p className="mt-1 text-xs text-slate-400">
              Jump straight into live capture or inspect agent executions.
            </p>
            <div className="mt-4 space-y-2.5">
              <button
                type="button"
                onClick={() => onNavigate("detect")}
                className="flex w-full items-center justify-between rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-3 text-sm font-semibold text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:brightness-110"
              >
                <span className="flex items-center gap-2.5">
                  <Camera className="h-4 w-4" />
                  Start Live Detection
                </span>
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => onNavigate("workflow")}
                className="flex w-full items-center justify-between rounded-xl border border-cyan-500/20 bg-navy-800/80 px-4 py-3 text-sm font-medium text-slate-100 transition hover:border-cyan-400/35 hover:bg-navy-700/80"
              >
                <span className="flex items-center gap-2.5">
                  <Sparkles className="h-4 w-4 text-cyan-300" />
                  Open Reporting Workflow
                </span>
                <ArrowRight className="h-4 w-4 text-slate-400" />
              </button>
            </div>
          </div>

          <div className="glass-panel flex-1 rounded-2xl p-5">
            <h2 className="text-sm font-semibold text-white">Backend Health</h2>
            <div className="mt-3.5 space-y-2.5">
              {[
                { label: "YOLO11n-seg Weights", ok: health?.yolo_model_found },
                { label: "OpenCage MCP (:8000)", ok: health?.opencage_mcp_online },
                { label: "Groq LLM Key", ok: health?.groq_key_configured },
                { label: "Tavily Search Key", ok: health?.tavily_key_configured },
                { label: "Gmail OAuth Credentials", ok: health?.gmail_oauth_ready },
              ].map((item) => (
                <div
                  key={item.label}
                  className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-navy-900/60 px-3 py-2 text-xs"
                >
                  <span className="text-slate-300">{item.label}</span>
                  <span
                    className={`inline-flex items-center gap-1 font-mono text-[11px] font-medium ${
                      item.ok ? "text-emerald-300" : "text-amber-300"
                    }`}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {item.ok ? "Ready" : "Offline"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Bottom row: Recent detections & Live activity */}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Detections</h2>
            <button
              type="button"
              onClick={() => onNavigate("history")}
              className="text-xs font-medium text-cyan-300 hover:text-cyan-200"
            >
              View all →
            </button>
          </div>
          {detections.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-cyan-500/20 bg-navy-900/40 py-10 text-center">
              <Camera className="h-8 w-8 text-slate-600" />
              <p className="mt-2 text-sm font-medium text-slate-300">
                No detections recorded yet
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Open Live Detection to stream camera frames to YOLO11n-seg.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {detections.slice(0, 5).map((det) => (
                <div
                  key={det.id}
                  className="flex items-center gap-3 rounded-xl border border-cyan-500/10 bg-navy-900/60 p-3 transition hover:border-cyan-400/25"
                >
                  {det.annotated_image_url ? (
                    <img
                      src={det.annotated_image_url}
                      alt="Detected pothole"
                      className="h-12 w-16 shrink-0 rounded-lg border border-cyan-500/20 object-cover"
                    />
                  ) : (
                    <div className="flex h-12 w-16 shrink-0 items-center justify-center rounded-lg border border-slate-800 bg-navy-800 text-slate-500">
                      <AlertTriangle className="h-4 w-4" />
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-medium text-white">
                        {det.pothole_count} pothole{det.pothole_count > 1 ? "s" : ""}
                      </p>
                      <span className="font-mono text-xs text-cyan-300">
                        {formatPercent(det.max_confidence)}
                      </span>
                    </div>
                    <p className="truncate font-mono text-[11px] text-slate-400">
                      {formatCoords(det.latitude, det.longitude, 5)} ·{" "}
                      {formatTimestamp(det.timestamp)}
                    </p>
                  </div>
                  <StatusBadge status={det.status} />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">Live Event Feed</h2>
          {activity.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-800 bg-navy-900/40 px-4 py-8 text-center text-xs text-slate-500">
              Real-time WebSocket events will appear here.
            </p>
          ) : (
            <div className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
              {activity.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-800/80 bg-navy-900/60 px-3 py-2.5 text-xs"
                >
                  <p className="leading-snug text-slate-200">{item.message}</p>
                  <p className="mt-1 font-mono text-[10px] text-slate-500">
                    {formatRelativeTime(item.ts)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
