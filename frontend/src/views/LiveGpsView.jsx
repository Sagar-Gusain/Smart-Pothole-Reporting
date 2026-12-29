import { useState } from "react";
import { Crosshair, MapPin, Navigation, RotateCcw, ShieldCheck } from "lucide-react";
import GpsMap from "../components/GpsMap";
import { formatCoords, formatTimestamp } from "../lib/format";

export default function LiveGpsView({
  coords,
  rawCoords,
  manualCoords,
  status,
  error,
  onStartGps,
  onSetManualPin,
  detections,
  focusCoords,
}) {
  const [pinMode, setPinMode] = useState(false);

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Telemetry Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="glass-panel rounded-2xl p-4">
          <p className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
            Latitude
          </p>
          <p className="mt-2 font-mono text-xl font-semibold text-white">
            {coords ? coords.latitude.toFixed(6) : "—"}
          </p>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <p className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
            Longitude
          </p>
          <p className="mt-2 font-mono text-xl font-semibold text-white">
            {coords ? coords.longitude.toFixed(6) : "—"}
          </p>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <p className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
            GPS Accuracy
          </p>
          <p className="mt-2 font-mono text-xl font-semibold text-cyan-300">
            {coords?.accuracy !== undefined && coords?.accuracy !== null
              ? `±${Math.round(coords.accuracy)} m`
              : "—"}
          </p>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <p className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
            Position Source
          </p>
          <p className="mt-2 flex items-center gap-2 text-sm font-semibold text-slate-100">
            <ShieldCheck
              className={`h-4 w-4 ${
                manualCoords
                  ? "text-amber-300"
                  : coords
                  ? "text-emerald-300"
                  : "text-slate-500"
              }`}
            />
            {manualCoords
              ? "Manual Pin"
              : rawCoords
              ? "Browser GPS"
              : status === "requesting"
              ? "Requesting..."
              : "Inactive"}
          </p>
        </div>
      </div>

      {/* Interactive Map */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Navigation className="h-4 w-4 text-cyan-300" />
              Interactive Road Map
            </h2>
            <p className="mt-0.5 text-xs text-slate-400">
              {pinMode
                ? "Click anywhere on the map to set a manual GPS override pin."
                : `${detections.filter((d) => d.latitude !== null).length} geotagged detection pin(s) plotted`}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onStartGps}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:brightness-110"
            >
              <Crosshair className="h-3.5 w-3.5" />
              {coords ? "Re-lock GPS" : "Get Live GPS"}
            </button>

            <button
              type="button"
              onClick={() => setPinMode((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
                pinMode
                  ? "border-amber-400/40 bg-amber-500/20 text-amber-200"
                  : "border-cyan-500/20 bg-navy-800 text-slate-200 hover:border-cyan-400/35"
              }`}
            >
              <MapPin className="h-3.5 w-3.5" />
              {pinMode ? "Click Map to Pin" : "Set Manual Pin"}
            </button>

            {manualCoords && (
              <button
                type="button"
                onClick={() => {
                  onSetManualPin(null, null);
                  setPinMode(false);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-navy-850 px-3 py-2 text-xs font-medium text-slate-300 hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Clear Pin
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-amber-400/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
            {error}
          </div>
        )}

        <GpsMap
          coords={coords}
          detections={detections}
          height="500px"
          allowPinClick={pinMode}
          focusCoords={focusCoords}
          onPinSelect={(lat, lng) => {
            onSetManualPin(lat, lng);
            setPinMode(false);
          }}
        />

        {/* Legend & timestamp */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-[11px] text-slate-400">
          <div className="flex flex-wrap items-center gap-4">
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />
              Live GPS / Detected
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
              Pending Approval / Manual Pin
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
              Submitted
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
              Error
            </span>
          </div>
          {coords && (
            <span className="font-mono">
              {formatCoords(coords.latitude, coords.longitude, 6)} · Updated{" "}
              {formatTimestamp(coords.timestamp)}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
