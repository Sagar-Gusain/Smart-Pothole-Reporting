export function formatTimestamp(ts) {
  if (!ts) return "—";
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return String(ts);
  return date.toLocaleString(undefined, {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatRelativeTime(ts) {
  if (!ts) return "";
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return "";
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 10) return "just now";
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}

export function formatCoords(lat, lng, digits = 6) {
  if (lat === null || lat === undefined || lng === null || lng === undefined) {
    return "No GPS fix";
  }
  return `${Number(lat).toFixed(digits)}, ${Number(lng).toFixed(digits)}`;
}

export function formatPercent(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "0%";
  return `${(Number(val) * 100).toFixed(1)}%`;
}

export const STATUS_META = {
  detected: {
    label: "Detected",
    className: "bg-cyan-500/15 text-cyan-300 border-cyan-400/30",
    dot: "bg-cyan-400",
  },
  in_progress: {
    label: "In Progress",
    className: "bg-blue-500/15 text-blue-300 border-blue-400/30",
    dot: "bg-blue-400",
  },
  running: {
    label: "Running",
    className: "bg-blue-500/15 text-blue-300 border-blue-400/30",
    dot: "bg-blue-400",
  },
  starting: {
    label: "Starting",
    className: "bg-blue-500/15 text-blue-300 border-blue-400/30",
    dot: "bg-blue-400",
  },
  pending_approval: {
    label: "Pending Approval",
    className: "bg-amber-500/15 text-amber-300 border-amber-400/30",
    dot: "bg-amber-400",
  },
  awaiting_approval: {
    label: "Awaiting Approval",
    className: "bg-amber-500/15 text-amber-300 border-amber-400/30",
    dot: "bg-amber-400",
  },
  submitted: {
    label: "Submitted",
    className: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
    dot: "bg-emerald-400",
  },
  completed: {
    label: "Completed",
    className: "bg-emerald-500/15 text-emerald-300 border-emerald-400/30",
    dot: "bg-emerald-400",
  },
  rejected: {
    label: "Cancelled",
    className: "bg-slate-500/15 text-slate-300 border-slate-400/30",
    dot: "bg-slate-400",
  },
  error: {
    label: "Error",
    className: "bg-rose-500/15 text-rose-300 border-rose-400/30",
    dot: "bg-rose-400",
  },
  no_detection: {
    label: "No Pothole",
    className: "bg-slate-500/15 text-slate-300 border-slate-400/30",
    dot: "bg-slate-400",
  },
};

export const WORKFLOW_STEP_DEFS = [
  {
    key: "detect_pothole",
    title: "Pothole Detection",
    subtitle: "YOLO11n-seg + OpenCV",
  },
  {
    key: "location_agent",
    title: "Location Resolution",
    subtitle: "OpenCage MCP reverse geocode",
  },
  {
    key: "authority_agent",
    title: "Authority Identification",
    subtitle: "Tavily MCP + Groq LLM",
  },
  {
    key: "mail_agent",
    title: "AI Email Generation",
    subtitle: "Groq formal complaint draft",
  },
  {
    key: "verify_email",
    title: "Email Verification",
    subtitle: "Syntax + DNS MX validation",
  },
  {
    key: "human_approval",
    title: "Human Approval",
    subtitle: "LangGraph interrupt gate",
  },
  {
    key: "send_email",
    title: "Email Submission",
    subtitle: "Gmail MCP dispatch",
  },
];
