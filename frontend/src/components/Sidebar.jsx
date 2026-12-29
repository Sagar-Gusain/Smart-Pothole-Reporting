import {
  Activity,
  Camera,
  History,
  LayoutDashboard,
  MapPin,
  Radar,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "detect", label: "Live Detection", icon: Camera },
  { id: "map", label: "Live GPS & Map", icon: MapPin },
  { id: "history", label: "Detection History", icon: History },
  { id: "workflow", label: "Reporting Workflow", icon: Activity },
];

export default function Sidebar({
  activeTab,
  onSelect,
  pendingApprovals = 0,
  mobileOpen,
  onCloseMobile,
}) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/75 backdrop-blur-sm lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-cyan-500/10 bg-[#060c1d]/95 backdrop-blur-xl transition-transform duration-300 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand */}
        <div className="flex h-16 items-center justify-between border-b border-cyan-500/10 px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600 shadow-lg shadow-cyan-500/25">
              <Radar className="h-5 w-5 text-slate-950" strokeWidth={2.5} />
            </div>
            <div>
              <p className="font-display text-sm font-bold tracking-tight text-white">
                RoadGuard AI
              </p>
              <p className="text-[10px] font-medium tracking-widest text-cyan-400 uppercase">
                Pothole Reporting
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1.5 p-3">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activeTab === id;
            const showBadge = id === "workflow" && pendingApprovals > 0;
            return (
              <button
                key={id}
                type="button"
                onClick={() => {
                  onSelect(id);
                  onCloseMobile();
                }}
                className={`group flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
                  active
                    ? "border border-cyan-400/25 bg-gradient-to-r from-cyan-500/18 to-blue-600/12 text-white shadow-inner shadow-cyan-500/10"
                    : "border border-transparent text-slate-400 hover:bg-navy-800/70 hover:text-slate-100"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 transition-colors ${
                      active
                        ? "text-cyan-300"
                        : "text-slate-500 group-hover:text-cyan-400"
                    }`}
                  />
                  {label}
                </span>
                {showBadge && (
                  <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-amber-500/20 px-1.5 font-mono text-[10px] font-semibold text-amber-300 ring-1 ring-amber-400/40">
                    {pendingApprovals}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* System architecture footer */}
        <div className="border-t border-cyan-500/10 p-4">
          <div className="rounded-xl border border-cyan-500/15 bg-navy-900/70 p-3">
            <p className="text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              Active Pipeline
            </p>
            <p className="mt-1 font-mono text-[11px] leading-relaxed text-cyan-200/90">
              YOLO11n-seg → OpenCage → Tavily → Groq → Gmail MCP
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
