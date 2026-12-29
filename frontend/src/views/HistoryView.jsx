import { useMemo, useState } from "react";
import {
  AlertTriangle,
  ExternalLink,
  MapPin,
  Search,
  Send,
  Trash2,
} from "lucide-react";
import StatusBadge from "../components/StatusBadge";
import { deleteDetection, startReport } from "../lib/api";
import { formatCoords, formatPercent, formatTimestamp } from "../lib/format";

export default function HistoryView({
  detections,
  coords,
  onDeleteLocal,
  onViewOnMap,
  onWorkflowStarted,
  onOpenReport,
}) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [busyId, setBusyId] = useState(null);
  const [actionError, setActionError] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return detections.filter((d) => {
      if (statusFilter !== "all" && d.status !== statusFilter) return false;
      if (!q) return true;
      return (
        String(d.id || "").toLowerCase().includes(q) ||
        formatCoords(d.latitude, d.longitude, 5).toLowerCase().includes(q) ||
        formatTimestamp(d.timestamp).toLowerCase().includes(q) ||
        String(d.status || "").toLowerCase().includes(q)
      );
    });
  }, [detections, query, statusFilter]);

  const handleStartReport = async (det) => {
    setActionError("");
    const lat = det.latitude ?? coords?.latitude;
    const lng = det.longitude ?? coords?.longitude;
    if (lat === null || lat === undefined || lng === null || lng === undefined) {
      setActionError(
        "This detection has no GPS fix. Enable Live GPS or set a manual pin first."
      );
      return;
    }
    setBusyId(det.id);
    try {
      const res = await startReport({
        detection_id: det.id,
        latitude: lat,
        longitude: lng,
      });
      onWorkflowStarted(res.thread_id);
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (id) => {
    try {
      await deleteDetection(id);
      onDeleteLocal(id);
    } catch (err) {
      setActionError(err.message);
    }
  };

  return (
    <div className="space-y-5 animate-fade-up">
      {/* Toolbar */}
      <div className="glass-panel flex flex-col gap-3 rounded-2xl p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 sm:max-w-sm">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search ID, coordinates, date or status..."
            className="w-full rounded-xl border border-cyan-500/15 bg-navy-900/80 py-2 pr-3 pl-9 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-cyan-400/50"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {["all", "detected", "pending_approval", "submitted", "error"].map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setStatusFilter(s)}
              className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-medium capitalize transition ${
                statusFilter === s
                  ? "border-cyan-400/40 bg-cyan-500/18 text-cyan-200"
                  : "border-slate-800 bg-navy-900/60 text-slate-400 hover:text-slate-200"
              }`}
            >
              {s.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>

      {actionError && (
        <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {actionError}
        </div>
      )}

      {/* Table */}
      <div className="glass-panel overflow-hidden rounded-2xl">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-14 text-center">
            <AlertTriangle className="h-8 w-8 text-slate-600" />
            <p className="mt-2.5 text-sm font-medium text-slate-300">
              No matching detections
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Capture frames in Live Detection to populate history.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead className="border-b border-cyan-500/10 bg-navy-900/70 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                <tr>
                  <th className="px-4 py-3">Snapshot</th>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Detections</th>
                  <th className="px-4 py-3">Confidence</th>
                  <th className="px-4 py-3">GPS Coordinates</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-cyan-500/10">
                {filtered.map((det) => (
                  <tr
                    key={det.id}
                    className="transition hover:bg-navy-800/45"
                  >
                    <td className="px-4 py-3">
                      {det.annotated_image_url ? (
                        <img
                          src={det.annotated_image_url}
                          alt="Pothole snapshot"
                          className="h-12 w-18 rounded-lg border border-cyan-500/20 object-cover"
                        />
                      ) : (
                        <div className="flex h-12 w-18 items-center justify-center rounded-lg border border-slate-800 bg-navy-900 text-slate-600">
                          —
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-200">
                      <div>{formatTimestamp(det.timestamp)}</div>
                      <div className="mt-0.5 text-[10px] text-slate-500">
                        ID: {det.id}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-semibold text-white">
                      {det.pothole_count}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-16 overflow-hidden rounded-full bg-navy-700">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-blue-500"
                            style={{
                              width: `${Math.min(100, Math.round((det.max_confidence || 0) * 100))}%`,
                            }}
                          />
                        </div>
                        <span className="font-mono text-cyan-300">
                          {formatPercent(det.max_confidence)}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-300">
                      {det.latitude !== null && det.longitude !== null ? (
                        <button
                          type="button"
                          onClick={() =>
                            onViewOnMap({
                              latitude: det.latitude,
                              longitude: det.longitude,
                            })
                          }
                          className="inline-flex items-center gap-1.5 text-cyan-300 hover:text-cyan-200"
                        >
                          <MapPin className="h-3.5 w-3.5" />
                          {formatCoords(det.latitude, det.longitude, 5)}
                        </button>
                      ) : (
                        <span className="text-slate-500">No GPS</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={det.status} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-2">
                        {det.report_id ? (
                          <button
                            type="button"
                            onClick={() => onOpenReport(det.report_id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-blue-400/30 bg-blue-500/15 px-2.5 py-1.5 text-[11px] font-medium text-blue-200 hover:bg-blue-500/25"
                          >
                            <ExternalLink className="h-3 w-3" />
                            View Report
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={busyId === det.id}
                            onClick={() => handleStartReport(det)}
                            className="inline-flex items-center gap-1 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-2.5 py-1.5 text-[11px] font-semibold text-slate-950 transition hover:brightness-110 disabled:opacity-50"
                          >
                            <Send className="h-3 w-3" />
                            {busyId === det.id ? "Starting..." : "Report"}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDelete(det.id)}
                          title="Delete record"
                          className="rounded-lg border border-slate-800 bg-navy-900 p-1.5 text-slate-500 transition hover:border-rose-400/35 hover:text-rose-300"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
