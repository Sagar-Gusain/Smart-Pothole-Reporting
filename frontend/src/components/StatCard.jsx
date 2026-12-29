export default function StatCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accent = "cyan",
  onClick,
}) {
  const accents = {
    cyan: {
      iconBg: "bg-cyan-500/15 text-cyan-300 border-cyan-400/25",
      glow: "from-cyan-500/12 via-transparent to-transparent",
      bar: "from-cyan-400 to-blue-500",
    },
    blue: {
      iconBg: "bg-blue-500/15 text-blue-300 border-blue-400/25",
      glow: "from-blue-500/12 via-transparent to-transparent",
      bar: "from-blue-400 to-indigo-500",
    },
    amber: {
      iconBg: "bg-amber-500/15 text-amber-300 border-amber-400/25",
      glow: "from-amber-500/12 via-transparent to-transparent",
      bar: "from-amber-400 to-orange-500",
    },
    emerald: {
      iconBg: "bg-emerald-500/15 text-emerald-300 border-emerald-400/25",
      glow: "from-emerald-500/12 via-transparent to-transparent",
      bar: "from-emerald-400 to-cyan-500",
    },
  };
  const style = accents[accent] || accents.cyan;

  const Wrapper = onClick ? "button" : "div";

  return (
    <Wrapper
      type={onClick ? "button" : undefined}
      onClick={onClick}
      className={`glass-panel glass-panel-hover relative overflow-hidden rounded-2xl p-5 text-left w-full ${
        onClick ? "cursor-pointer" : ""
      }`}
    >
      <div
        className={`pointer-events-none absolute inset-0 bg-gradient-to-br ${style.glow}`}
      />
      <div className="relative flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-medium tracking-wider text-slate-400 uppercase">
            {label}
          </p>
          <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-white tabular-nums">
            {value}
          </p>
          {sublabel && (
            <p className="mt-1.5 text-xs text-slate-400">{sublabel}</p>
          )}
        </div>
        {Icon && (
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${style.iconBg}`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
      <div
        className={`mt-4 h-0.5 w-16 rounded-full bg-gradient-to-r ${style.bar} opacity-80`}
      />
    </Wrapper>
  );
}
