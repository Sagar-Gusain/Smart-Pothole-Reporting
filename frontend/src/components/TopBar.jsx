import { Menu, RefreshCw, Wifi, WifiOff } from "lucide-react";

const VIEW_TITLES = {
  dashboard: {
    title: "Operations Dashboard",
    subtitle: "Real-time overview of pothole detections, AI drafts, approvals & submissions",
  },
  detect: {
    title: "Live Detection Studio",
    subtitle: "Webcam stream with real-time YOLO11n-seg segmentation overlays over WebSocket",
  },
  map: {
    title: "Live GPS & Geospatial Map",
    subtitle: "Browser geolocation telemetry with interactive pothole detection pins",
  },
  history: {
    title: "Detection History",
    subtitle: "Recorded pothole events with timestamps, confidence scores & GPS coordinates",
  },
  workflow: {
    title: "Agentic Reporting Workflow",
    subtitle: "Live LangGraph multi-agent execution, verification & human-in-the-loop approval",
  },
};

function ServicePill({ label, ok }) {
  return (
    <span
      className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium xl:inline-flex ${
        ok
          ? "border-emerald-400/25 bg-emerald-500/10 text-emerald-300"
          : "border-slate-700 bg-slate-800/70 text-slate-400"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          ok ? "bg-emerald-400" : "bg-slate-500"
        }`}
      />
      {label}
    </span>
  );
}

export default function TopBar({
  activeTab,
  connected,
  health,
  onOpenMobile,
  onRefresh,
}) {
  const meta = VIEW_TITLES[activeTab] || VIEW_TITLES.dashboard;

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-cyan-500/10 bg-[#050b1c]/85 px-4 backdrop-blur-xl sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobile}
          className="rounded-lg border border-cyan-500/15 bg-navy-850 p-2 text-slate-300 hover:text-white lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div className="min-w-0">
          <h1 className="truncate text-base font-bold tracking-tight text-white sm:text-lg">
            {meta.title}
          </h1>
          <p className="hidden truncate text-xs text-slate-400 sm:block">
            {meta.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <ServicePill label="YOLO11n-seg" ok={Boolean(health?.yolo_model_found)} />
        <ServicePill label="OpenCage MCP" ok={Boolean(health?.opencage_mcp_online)} />
        <ServicePill label="Gmail OAuth" ok={Boolean(health?.gmail_oauth_ready)} />

        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
            connected
              ? "border-cyan-400/30 bg-cyan-500/12 text-cyan-200"
              : "border-rose-400/30 bg-rose-500/12 text-rose-200"
          }`}
        >
          {connected ? (
            <Wifi className="h-3 w-3 text-cyan-300" />
          ) : (
            <WifiOff className="h-3 w-3 text-rose-300" />
          )}
          <span className="hidden sm:inline">
            {connected ? "WS Live" : "Offline"}
          </span>
        </span>

        <button
          type="button"
          onClick={onRefresh}
          title="Refresh backend status"
          className="rounded-lg border border-cyan-500/15 bg-navy-850 p-2 text-slate-300 transition hover:border-cyan-400/35 hover:text-cyan-200"
        >
          <RefreshCw className="h-3.5 w-3.5" />
        </button>
      </div>
    </header>
  );
}
