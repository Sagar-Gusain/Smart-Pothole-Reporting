import { STATUS_META } from "../lib/format";

export default function StatusBadge({ status, pulse = false }) {
  const meta = STATUS_META[status] || {
    label: status || "Unknown",
    className: "bg-slate-500/15 text-slate-300 border-slate-400/30",
    dot: "bg-slate-400",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide whitespace-nowrap ${meta.className}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${meta.dot} ${
          pulse ? "animate-pulse" : ""
        }`}
      />
      {meta.label}
    </span>
  );
}
