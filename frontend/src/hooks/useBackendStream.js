import { useCallback, useEffect, useRef, useState } from "react";
import { fetchDashboard, fetchHealth, getWsUrl } from "../lib/api";

const EMPTY_METRICS = {
  total_potholes_detected: 0,
  detection_events: 0,
  reports_generated: 0,
  pending_approvals: 0,
  submitted_reports: 0,
};

export function useBackendStream() {
  const [connected, setConnected] = useState(false);
  const [health, setHealth] = useState(null);
  const [metrics, setMetrics] = useState(EMPTY_METRICS);
  const [detections, setDetections] = useState([]);
  const [reports, setReports] = useState([]);
  const [activity, setActivity] = useState([]);
  const [activeReportId, setActiveReportId] = useState(null);
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);

  const pushActivity = useCallback((event, message, tone = "info") => {
    setActivity((prev) => [
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        event,
        message,
        tone,
        ts: new Date().toISOString(),
      },
      ...prev.slice(0, 29),
    ]);
  }, []);

  const upsertReport = useCallback((incoming) => {
    if (!incoming?.thread_id) return;
    setReports((prev) => {
      const idx = prev.findIndex((r) => r.thread_id === incoming.thread_id);
      if (idx === -1) return [incoming, ...prev];
      const next = [...prev];
      next[idx] = incoming;
      return next;
    });
  }, []);

  const upsertDetection = useCallback((incoming) => {
    if (!incoming?.id) return;
    setDetections((prev) => {
      const idx = prev.findIndex((d) => d.id === incoming.id);
      if (idx === -1) return [incoming, ...prev];
      const next = [...prev];
      next[idx] = { ...next[idx], ...incoming };
      return next;
    });
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch {
      setHealth(null);
    }
  }, []);

  const refreshDashboard = useCallback(async () => {
    try {
      const data = await fetchDashboard();
      if (data.metrics) setMetrics(data.metrics);
      if (Array.isArray(data.reports)) setReports(data.reports);
      if (Array.isArray(data.recent_detections)) {
        // Hydrate detections via initial snapshot too
        setDetections((prev) => (prev.length === 0 ? data.recent_detections : prev));
      }
    } catch {
      // Backend might still be starting
    }
  }, []);

  useEffect(() => {
    refreshHealth();
    refreshDashboard();
    const healthInterval = setInterval(refreshHealth, 15000);
    return () => clearInterval(healthInterval);
  }, [refreshHealth, refreshDashboard]);

  useEffect(() => {
    let cancelled = false;

    function connect() {
      if (cancelled) return;
      const ws = new WebSocket(getWsUrl("/ws/workflows"));
      wsRef.current = ws;

      ws.onopen = () => {
        if (!cancelled) setConnected(true);
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          const { event, data } = msg;

          if (event === "initial_state") {
            if (data.metrics) setMetrics(data.metrics);
            if (Array.isArray(data.reports)) setReports(data.reports);
            if (Array.isArray(data.detections)) setDetections(data.detections);
            return;
          }
          if (event === "dashboard_updated") {
            setMetrics(data);
            return;
          }
          if (event === "detection_saved") {
            upsertDetection(data);
            pushActivity(
              "detection",
              `${data.pothole_count} pothole(s) detected (${(data.max_confidence * 100).toFixed(1)}% conf)`,
              "cyan"
            );
            return;
          }
          if (event === "workflow_started") {
            upsertReport(data.report);
            setActiveReportId(data.report.thread_id);
            pushActivity("workflow", `Workflow started (${data.report.thread_id})`, "blue");
            return;
          }
          if (event === "workflow_resumed") {
            upsertReport(data.report);
            pushActivity("workflow", `Resuming workflow (${data.report.thread_id})`, "blue");
            return;
          }
          if (event === "node_completed") {
            upsertReport(data.report);
            pushActivity(
              "node",
              `${data.node}: ${data.report?.stages?.[data.node]?.summary || "completed"}`,
              data.node === "handle_error" ? "rose" : "info"
            );
            return;
          }
          if (event === "awaiting_approval") {
            upsertReport(data.report);
            setActiveReportId(data.report.thread_id);
            pushActivity(
              "approval",
              `Human approval required for ${data.report?.interrupt_payload?.authority_name || data.report.thread_id}`,
              "amber"
            );
            return;
          }
          if (event === "workflow_completed") {
            upsertReport(data.report);
            if (data.report?.status === "submitted") {
              pushActivity(
                "submitted",
                `Report email submitted (${data.report.thread_id})`,
                "emerald"
              );
            }
            return;
          }
          if (event === "workflow_error") {
            upsertReport(data.report);
            pushActivity("error", `Workflow error: ${data.error}`, "rose");
          }
        } catch {
          // Ignore malformed payloads
        }
      };

      ws.onclose = () => {
        if (cancelled) return;
        setConnected(false);
        reconnectTimerRef.current = setTimeout(connect, 2500);
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();

    return () => {
      cancelled = true;
      clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [pushActivity, upsertDetection, upsertReport]);

  return {
    connected,
    health,
    metrics,
    detections,
    setDetections,
    reports,
    upsertReport,
    activity,
    activeReportId,
    setActiveReportId,
    refreshHealth,
    refreshDashboard,
    pushActivity,
  };
}
