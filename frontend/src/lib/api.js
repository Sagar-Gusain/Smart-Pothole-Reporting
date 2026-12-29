export const API_BASE = import.meta.env.VITE_API_BASE || "";

export function getWsUrl(path) {
  if (import.meta.env.VITE_WS_BASE) {
    return `${import.meta.env.VITE_WS_BASE}${path}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}${path}`;
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

export async function fetchDashboard() {
  const res = await fetch(`${API_BASE}/api/dashboard`);
  if (!res.ok) throw new Error(`Dashboard fetch failed (${res.status})`);
  return res.json();
}

export async function fetchDetections() {
  const res = await fetch(`${API_BASE}/api/detections`);
  if (!res.ok) throw new Error(`Detections fetch failed (${res.status})`);
  return res.json();
}

export async function deleteDetection(id) {
  const res = await fetch(`${API_BASE}/api/detections/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(`Delete failed (${res.status})`);
  return res.json();
}

export async function fetchReports() {
  const res = await fetch(`${API_BASE}/api/reports`);
  if (!res.ok) throw new Error(`Reports fetch failed (${res.status})`);
  return res.json();
}

export async function startReport(payload) {
  const res = await fetch(`${API_BASE}/api/reports/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Failed to start workflow (${res.status})`);
  }
  return data;
}

export async function submitApprovalDecision(threadId, { approved, feedback = "" }) {
  const res = await fetch(`${API_BASE}/api/reports/${threadId}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved, feedback }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Decision failed (${res.status})`);
  }
  return data;
}
