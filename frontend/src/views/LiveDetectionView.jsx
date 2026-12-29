import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Camera,
  CameraOff,
  Crosshair,
  Film,
  MapPin,
  Play,
  Send,
  SlidersHorizontal,
  Square,
  Zap,
} from "lucide-react";
import { getWsUrl, startReport } from "../lib/api";
import { formatCoords, formatPercent } from "../lib/format";

export default function LiveDetectionView({
  coords,
  gpsStatus,
  gpsError,
  onStartGps,
  health,
  onWorkflowStarted,
  pushActivity,
}) {
  const videoRef = useRef(null);
  const overlayRef = useRef(null);
  const captureRef = useRef(null);
  const wsRef = useRef(null);
  const streamRef = useRef(null);
  const inFlightRef = useRef(false);
  const runningRef = useRef(false);
  const loopTimerRef = useRef(null);
  const forceSaveRef = useRef(false);
  const lastFrameSentRef = useRef(0);

  const [isStreaming, setIsStreaming] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [confThreshold, setConfThreshold] = useState(0.25);
  const [saveOnDetect, setSaveOnDetect] = useState(true);
  const [autoReport, setAutoReport] = useState(false);
  const [cooldownSec, setCooldownSec] = useState(4);
  const [telemetry, setTelemetry] = useState({
    count: 0,
    maxConf: 0,
    inferenceMs: 0,
    fps: 0,
    lastSaved: null,
  });
  const [startingRefVideo, setStartingRefVideo] = useState(false);
  const [refError, setRefError] = useState("");

  // Keep latest values accessible inside WS / animation loop without restarts
  const settingsRef = useRef({
    confThreshold,
    saveOnDetect,
    autoReport,
    cooldownSec,
    coords,
  });
  useEffect(() => {
    settingsRef.current = {
      confThreshold,
      saveOnDetect,
      autoReport,
      cooldownSec,
      coords,
    };
  }, [confThreshold, saveOnDetect, autoReport, cooldownSec, coords]);

  const drawOverlay = useCallback((detections = [], frameW = 0, frameH = 0) => {
    const canvas = overlayRef.current;
    const video = videoRef.current;
    if (!canvas || !video) return;

    const width = video.clientWidth || frameW || 640;
    const height = video.clientHeight || frameH || 360;
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }

    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, width, height);

    detections.forEach((det) => {
      // 1. Segmentation mask polygon overlay
      if (Array.isArray(det.polygon) && det.polygon.length > 2) {
        ctx.beginPath();
        det.polygon.forEach(([px, py], i) => {
          const x = px * width;
          const y = py * height;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.fillStyle = "rgba(34, 211, 238, 0.28)";
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#22d3ee";
        ctx.stroke();
      }

      // 2. Bounding box + confidence pill
      if (Array.isArray(det.box) && det.box.length === 4) {
        const [x1, y1, x2, y2] = det.box;
        const bx = x1 * width;
        const by = y1 * height;
        const bw = (x2 - x1) * width;
        const bh = (y2 - y1) * height;

        ctx.strokeStyle = "#38bdf8";
        ctx.lineWidth = 2;
        ctx.setLineDash([6, 4]);
        ctx.strokeRect(bx, by, bw, bh);
        ctx.setLineDash([]);

        const label = `${det.label || "Pothole"} ${(det.confidence * 100).toFixed(1)}%`;
        ctx.font = "600 12px 'JetBrains Mono', monospace";
        const tw = ctx.measureText(label).width;
        const tagY = Math.max(0, by - 22);
        ctx.fillStyle = "rgba(4, 14, 34, 0.9)";
        ctx.fillRect(bx, tagY, tw + 14, 20);
        ctx.strokeStyle = "rgba(34, 211, 238, 0.7)";
        ctx.lineWidth = 1;
        ctx.strokeRect(bx, tagY, tw + 14, 20);
        ctx.fillStyle = "#67e8f9";
        ctx.fillText(label, bx + 7, tagY + 14);
      }
    });
  }, []);

  const sendNextFrame = useCallback(() => {
    if (!runningRef.current) return;
    const ws = wsRef.current;
    const video = videoRef.current;
    const capture = captureRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN || !video || !capture) return;
    if (video.readyState < 2 || inFlightRef.current) return;

    const srcW = video.videoWidth || 640;
    const srcH = video.videoHeight || 360;
    const targetW = Math.min(640, srcW);
    const targetH = Math.round((srcH / srcW) * targetW);
    capture.width = targetW;
    capture.height = targetH;

    const cctx = capture.getContext("2d");
    cctx.drawImage(video, 0, 0, targetW, targetH);
    const dataUrl = capture.toDataURL("image/jpeg", 0.72);

    const { confThreshold: conf, saveOnDetect: save, autoReport: auto, cooldownSec: cd, coords: gps } =
      settingsRef.current;

    inFlightRef.current = true;
    lastFrameSentRef.current = performance.now();

    const forceSave = forceSaveRef.current;
    forceSaveRef.current = false;

    ws.send(
      JSON.stringify({
        frame: dataUrl,
        conf_threshold: conf,
        save_on_detect: save,
        auto_report: auto,
        cooldown_sec: cd,
        force_save: forceSave,
        latitude: gps?.latitude ?? null,
        longitude: gps?.longitude ?? null,
        accuracy: gps?.accuracy ?? null,
        timestamp: new Date().toISOString(),
      })
    );
  }, []);

  const stopCamera = useCallback(() => {
    runningRef.current = false;
    inFlightRef.current = false;
    clearInterval(loopTimerRef.current);
    loopTimerRef.current = null;

    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setWsConnected(false);

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    drawOverlay([]);
    setIsStreaming(false);
    setTelemetry((prev) => ({ ...prev, count: 0, maxConf: 0, fps: 0 }));
  }, [drawOverlay]);

  const startCamera = useCallback(async () => {
    setCameraError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Camera API is not supported in this browser or context (requires HTTPS or localhost).");
      return;
    }

    // Start browser GPS concurrently
    if (gpsStatus !== "active" && gpsStatus !== "requesting") {
      onStartGps();
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });

      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      const ws = new WebSocket(getWsUrl("/ws/detect"));
      wsRef.current = ws;

      ws.onopen = () => {
        setWsConnected(true);
        runningRef.current = true;
        setIsStreaming(true);
        sendNextFrame();
        // Safety poll in case a frame was skipped before video was ready
        loopTimerRef.current = setInterval(() => {
          if (runningRef.current && !inFlightRef.current) {
            sendNextFrame();
          }
        }, 250);
      };

      ws.onmessage = (evt) => {
        inFlightRef.current = false;
        try {
          const msg = JSON.parse(evt.data);
          if (msg.type === "error") {
            setCameraError(msg.error || "YOLO inference error.");
            return;
          }
          if (msg.type === "detection_result") {
            const elapsed = Math.max(1, performance.now() - lastFrameSentRef.current);
            drawOverlay(msg.detections || [], msg.frame_width, msg.frame_height);
            setTelemetry((prev) => ({
              count: msg.pothole_count || 0,
              maxConf: msg.max_confidence || 0,
              inferenceMs: msg.inference_ms || 0,
              fps: Number((1000 / elapsed).toFixed(1)),
              lastSaved: msg.saved_detection || prev.lastSaved,
            }));
          }
        } catch {
          // ignore malformed payload
        }
        if (runningRef.current) {
          setTimeout(sendNextFrame, 40);
        }
      };

      ws.onerror = () => {
        setCameraError("WebSocket connection to YOLO backend (/ws/detect) failed.");
      };

      ws.onclose = () => {
        setWsConnected(false);
      };
    } catch (err) {
      setCameraError(
        err?.name === "NotAllowedError"
          ? "Camera permission denied. Allow camera access in your browser and try again."
          : err?.message || "Failed to access webcam."
      );
      stopCamera();
    }
  }, [drawOverlay, gpsStatus, onStartGps, sendNextFrame, stopCamera]);

  useEffect(() => {
    return () => stopCamera();
  }, [stopCamera]);

  const handleCaptureReport = async () => {
    const det = telemetry.lastSaved;
    if (!det) {
      forceSaveRef.current = true;
      pushActivity?.("info", "Waiting for next pothole frame to save snapshot...", "info");
      return;
    }
    if (!coords && det.latitude === null) {
      setCameraError("GPS coordinates are required before starting the reporting workflow.");
      return;
    }
    try {
      const res = await startReport({
        detection_id: det.id,
        latitude: coords?.latitude ?? det.latitude,
        longitude: coords?.longitude ?? det.longitude,
        conf_threshold: confThreshold,
      });
      onWorkflowStarted?.(res.thread_id);
    } catch (err) {
      setCameraError(err.message);
    }
  };

  const handleRunReferenceVideo = async () => {
    setRefError("");
    const lat = coords?.latitude ?? 28.6129332;
    const lng = coords?.longitude ?? 77.2294928;
    setStartingRefVideo(true);
    try {
      const res = await startReport({
        use_reference_video: true,
        latitude: lat,
        longitude: lng,
        conf_threshold: confThreshold,
        frame_step: 10,
      });
      onWorkflowStarted?.(res.thread_id);
    } catch (err) {
      setRefError(err.message);
    } finally {
      setStartingRefVideo(false);
    }
  };

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Main viewport + controls */}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="glass-panel overflow-hidden rounded-2xl xl:col-span-2">
          {/* Viewport header */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-cyan-500/10 px-5 py-3.5">
            <div className="flex items-center gap-2.5">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  isStreaming
                    ? "bg-cyan-400 pulse-ring"
                    : "bg-slate-600"
                }`}
              />
              <span className="text-sm font-semibold text-white">
                {isStreaming ? "Live YOLO11n-seg Stream" : "Camera Standby"}
              </span>
              {wsConnected && (
                <span className="rounded-full border border-cyan-400/25 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] text-cyan-200">
                  WS Connected
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              {!isStreaming ? (
                <button
                  type="button"
                  onClick={startCamera}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-semibold text-slate-950 shadow-lg shadow-cyan-500/25 transition hover:brightness-110"
                >
                  <Play className="h-3.5 w-3.5 fill-current" />
                  Start Camera
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopCamera}
                  className="inline-flex items-center gap-2 rounded-xl border border-rose-400/35 bg-rose-500/15 px-4 py-2 text-xs font-semibold text-rose-200 transition hover:bg-rose-500/25"
                >
                  <Square className="h-3.5 w-3.5 fill-current" />
                  Stop Camera
                </button>
              )}
            </div>
          </div>

          {/* Video + Segmentation Overlay */}
          <div className="relative aspect-video w-full overflow-hidden bg-[#030712]">
            <video
              ref={videoRef}
              playsInline
              muted
              className="h-full w-full object-cover"
            />
            <canvas
              ref={overlayRef}
              className="pointer-events-none absolute inset-0 h-full w-full"
            />
            <canvas ref={captureRef} className="hidden" />

            {isStreaming && (
              <div className="pointer-events-none absolute inset-x-0 top-0 h-16 bg-gradient-to-b from-cyan-400/12 to-transparent animate-scanline" />
            )}

            {!isStreaming && (
              <div className="absolute inset-0 flex flex-col items-center justify-center px-6 text-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-cyan-500/20 bg-navy-850/90 text-cyan-300 shadow-lg shadow-cyan-500/10">
                  <Camera className="h-7 w-7" />
                </div>
                <p className="mt-4 font-display text-base font-semibold text-white">
                  Ready for live road inspection
                </p>
                <p className="mt-1.5 max-w-md text-xs text-slate-400">
                  Click <span className="font-semibold text-cyan-300">Start Camera</span> to stream webcam frames to your trained YOLO11n-seg model with real-time segmentation overlays and simultaneous browser GPS tracking.
                </p>
              </div>
            )}

            {/* Telemetry HUD */}
            {isStreaming && (
              <div className="absolute top-3 left-3 flex flex-wrap gap-2">
                <div className="rounded-lg border border-cyan-400/25 bg-slate-950/75 px-2.5 py-1 font-mono text-[11px] text-cyan-200 backdrop-blur-md">
                  {telemetry.count} pothole{telemetry.count === 1 ? "" : "s"}
                </div>
                <div className="rounded-lg border border-slate-700/80 bg-slate-950/75 px-2.5 py-1 font-mono text-[11px] text-slate-200 backdrop-blur-md">
                  {telemetry.fps} FPS · {telemetry.inferenceMs} ms
                </div>
                {telemetry.maxConf > 0 && (
                  <div className="rounded-lg border border-emerald-400/30 bg-emerald-950/75 px-2.5 py-1 font-mono text-[11px] text-emerald-200 backdrop-blur-md">
                    Peak {formatPercent(telemetry.maxConf)}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Live GPS strip */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-cyan-500/10 bg-navy-900/70 px-5 py-3 text-xs">
            <div className="flex items-center gap-2.5">
              <MapPin
                className={`h-4 w-4 ${
                  coords ? "text-cyan-300" : "text-slate-500"
                }`}
              />
              {coords ? (
                <span className="font-mono text-slate-200">
                  {formatCoords(coords.latitude, coords.longitude, 6)}{" "}
                  <span className="text-cyan-300">
                    (±{Math.round(coords.accuracy || 0)} m)
                  </span>
                </span>
              ) : (
                <span className="text-slate-400">
                  {gpsError || `GPS status: ${gpsStatus}`}
                </span>
              )}
            </div>
            <button
              type="button"
              onClick={onStartGps}
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/25 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-cyan-200 transition hover:bg-cyan-500/20"
            >
              <Crosshair className="h-3 w-3" />
              {coords ? "Refresh GPS" : "Enable GPS"}
            </button>
          </div>
        </div>

        {/* Right Controls Panel */}
        <div className="space-y-5">
          {cameraError && (
            <div className="flex items-start gap-2.5 rounded-xl border border-rose-400/35 bg-rose-500/10 p-3.5 text-xs text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" />
              <span>{cameraError}</span>
            </div>
          )}

          {/* Detection Settings */}
          <div className="glass-panel rounded-2xl p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <SlidersHorizontal className="h-4 w-4 text-cyan-300" />
              Inference Controls
            </div>

            <div className="mt-4 space-y-4">
              <div>
                <div className="mb-1.5 flex items-center justify-between text-xs">
                  <span className="text-slate-400">Confidence Threshold</span>
                  <span className="font-mono font-semibold text-cyan-300">
                    {confThreshold.toFixed(2)}
                  </span>
                </div>
                <input
                  type="range"
                  min="0.1"
                  max="0.85"
                  step="0.05"
                  value={confThreshold}
                  onChange={(e) => setConfThreshold(Number(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-navy-700 accent-cyan-400"
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between text-xs">
                  <span className="text-slate-400">Save Cooldown</span>
                  <span className="font-mono font-semibold text-cyan-300">
                    {cooldownSec}s
                  </span>
                </div>
                <input
                  type="range"
                  min="2"
                  max="15"
                  step="1"
                  value={cooldownSec}
                  onChange={(e) => setCooldownSec(Number(e.target.value))}
                  className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-navy-700 accent-cyan-400"
                />
              </div>

              <label className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-800 bg-navy-900/60 px-3.5 py-2.5 text-xs">
                <span className="text-slate-200">Save snapshots to history</span>
                <input
                  type="checkbox"
                  checked={saveOnDetect}
                  onChange={(e) => setSaveOnDetect(e.target.checked)}
                  className="h-4 w-4 rounded accent-cyan-400"
                />
              </label>

              <label className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-800 bg-navy-900/60 px-3.5 py-2.5 text-xs">
                <span className="flex items-center gap-1.5 text-slate-200">
                  <Zap className="h-3.5 w-3.5 text-amber-300" />
                  Auto-start report workflow
                </span>
                <input
                  type="checkbox"
                  checked={autoReport}
                  onChange={(e) => setAutoReport(e.target.checked)}
                  className="h-4 w-4 rounded accent-cyan-400"
                />
              </label>
            </div>
          </div>

          {/* Latest Captured Snapshot */}
          <div className="glass-panel rounded-2xl p-5">
            <h3 className="text-sm font-semibold text-white">
              Latest Captured Pothole
            </h3>
            {telemetry.lastSaved ? (
              <div className="mt-3 space-y-3">
                {telemetry.lastSaved.annotated_image_url && (
                  <img
                    src={telemetry.lastSaved.annotated_image_url}
                    alt="Latest detected pothole"
                    className="h-36 w-full rounded-xl border border-cyan-500/20 object-cover"
                  />
                )}
                <div className="flex items-center justify-between font-mono text-xs">
                  <span className="text-slate-300">
                    {telemetry.lastSaved.pothole_count} detected
                  </span>
                  <span className="text-cyan-300">
                    {formatPercent(telemetry.lastSaved.max_confidence)}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={handleCaptureReport}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:brightness-110"
                >
                  <Send className="h-3.5 w-3.5" />
                  Start Reporting Workflow
                </button>
              </div>
            ) : (
              <div className="mt-3 rounded-xl border border-dashed border-slate-800 bg-navy-900/40 px-4 py-6 text-center text-xs text-slate-500">
                <CameraOff className="mx-auto mb-2 h-5 w-5 text-slate-600" />
                Waiting for a pothole detection snapshot...
              </div>
            )}
          </div>

          {/* Reference video runner for desktop testing */}
          {health?.reference_video_available && (
            <div className="glass-panel rounded-2xl p-5">
              <div className="flex items-center gap-2 text-sm font-semibold text-white">
                <Film className="h-4 w-4 text-blue-300" />
                Test With Reference Video
              </div>
              <p className="mt-1.5 text-xs text-slate-400">
                No camera pointed at a road? Run the full unmodified LangGraph workflow on{" "}
                <span className="font-mono text-slate-300">
                  13834838_1920_1080_30fps.mp4
                </span>
                .
              </p>
              {refError && (
                <p className="mt-2 text-xs text-rose-300">{refError}</p>
              )}
              <button
                type="button"
                disabled={startingRefVideo}
                onClick={handleRunReferenceVideo}
                className="mt-3.5 flex w-full items-center justify-center gap-2 rounded-xl border border-blue-400/30 bg-blue-500/15 px-4 py-2.5 text-xs font-semibold text-blue-200 transition hover:bg-blue-500/25 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {startingRefVideo ? "Starting Workflow..." : "Run Reference Workflow"}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
